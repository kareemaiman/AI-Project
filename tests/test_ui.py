"""Tests for the pygame interface and the application controller, run headless."""

import shutil
from pathlib import Path

import pygame
import pygame_gui
import pytest

from core.models import RouteConfig, ScheduleEvent, TrainAgent
from main import App
from ui import (SimulatorUI, draw_map, draw_map_background, draw_overlay_info, draw_tab_config,
                draw_tab_schedules, draw_tab_stats, draw_tab_table, render_gantt_surface)
from ui.event_handler import MapInteractionHandler


@pytest.fixture
def app(tmp_path):
    """A running application that saves maps to a temporary folder."""
    for source in Path("data/maps").glob("*.json"):
        shutil.copy(source, tmp_path)
    application = App()
    application.scenario_mgr.maps_dir = tmp_path
    yield application
    pygame.quit()


def click(pos, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button)


def press(app, element):
    app._handle_button_press(element)
    app.draw()


def test_drawing_functions(line, cfg):
    pygame.init()
    screen = pygame.Surface((1280, 720))
    font = pygame.font.SysFont("Arial", 14)
    g = line("AJB", tracks=2)
    g.junctions.add("J")
    background = cfg.get_color("bg")
    screen.fill(background)
    draw_map_background(screen, 640, 480, 1.0, 0, 0, cfg)
    agent = TrainAgent(1, (255, 0, 0), "A", on_network=True, status="MOVING",
                       current_event=ScheduleEvent(1, "A", "J", 0, 10), visual_pos=(50, 0))
    hidden = TrainAgent(2, (0, 255, 0), "B", visual_pos=(300, 300))
    draw_map(screen, g, {1: agent, 2: hidden}, "A", 1.0, lambda x, y: (int(x) + 100, int(y) + 300), font, cfg)
    assert screen.get_at((150, 300))[:3] == (255, 0, 0)
    assert screen.get_at((400, 600))[:3] != (0, 255, 0)  # Off-network trains are not drawn

    def draws(function, *args):
        """True if the call put something on a blank screen."""
        screen.fill((0, 0, 0))
        function(screen, *args)
        return pygame.transform.threshold(None, screen, (0, 0, 0), (0, 0, 0, 0), set_behavior=0) < screen.get_width() * screen.get_height()

    trains = {1: RouteConfig(1, ["A", "B"], (255, 0, 0), priority=1)}
    rects = []
    assert draws(draw_tab_config, 900, 350, font, font, font, 1.0, "message", cfg)
    assert draws(draw_tab_schedules, 900, 350, font, font, font, trains, rects, 1, "note", cfg)
    assert [tid for _, tid in rects] == [1] and rects[0][0].x >= 900
    assert draws(draw_tab_stats, 900, 350, font, font, font, 1.0, 2, 3, {1: agent}, 720, cfg)
    chart = render_gantt_surface(g, [ScheduleEvent(1, "A", "J", 86000, 87000, (9, 9, 200))], font, 350, cfg)
    assert any(chart.get_at((x, 40))[:3] == (9, 9, 200) for x in range(chart.get_width()))
    assert draws(draw_tab_table, 900, 350, font, font, chart, 0, 3600, 720, cfg)
    assert draws(draw_tab_table, 900, 350, font, font, None, 0, 3600, 720, cfg)
    assert draws(draw_overlay_info, font, 90061, cfg)
    assert draws(draw_map_background, 640, 480, 1.0, 0, 0, cfg)


def test_widgets(cfg):
    pygame.init()
    pygame.display.set_mode((1280, 720))
    ui = SimulatorUI(pygame_gui.UIManager((1280, 720)), cfg, 1280, 720)
    x, width, content, tab = ui.get_layout_metrics()
    assert x + width == 1280 and content == width - 30 and tab == width // 4
    ui.setup_ui("SCHEDULES", "FIRST_FIT", 2.0, "HUB")
    assert ui.input_tid.visible and not ui.input_name.visible
    ui.update_visibility("CONFIG")
    assert ui.input_name.visible and not ui.input_tid.visible
    ui.update_stops_dropdown(["B", "A"], "CONFIG")
    ui.update_stops_dropdown(["A"], "SCHEDULES")
    pygame.quit()


def test_map_interaction(line):
    g = line("ABC")
    handler = MapInteractionHandler()
    world = lambda x, y: (x, y)
    assert handler.handle_map_click(click((0, 0)), g, True, 1.0, world)[0] == "A"
    _, modified, message = handler.handle_map_click(click((200, 0)), g, True, 1.0, world)
    assert modified and g.graph.has_edge("A", "C") and "Linked" in message
    handler.handle_map_click(click((0, 0)), g, True, 1.0, world)
    assert handler.handle_map_click(click((0, 0)), g, True, 1.0, world)[0] is None
    assert "Deleted Track" in handler.handle_map_click(click((50, 0), 3), g, True, 1.0, world)[2]
    assert "Deleted Station" in handler.handle_map_click(click((0, 0), 3), g, True, 1.0, world)[2]
    handler.handle_map_click(click((500, 500)), g, True, 1.0, world)
    assert handler.is_dragging_map


def test_app_camera_maps_and_solvers(app):
    app.zoom, app.cam_offset_x = 2.0, 10
    assert app.to_world(*app.to_screen(5, 6)) == (5, 6)
    app.load_scenario("hub")
    assert app.scenario_name == "HUB"
    app.cycle_scenario()
    assert app.scenario_name != "HUB"
    app.generate_random_network()
    assert app.scenario_name == "RANDOM"
    app.save_current_map()
    assert "Saved" in app.feedback_message


def test_app_train_editing_and_simulation(app):
    app.ui.input_tid.set_text("7")
    app.ui.input_tcolor.set_text("1,2")
    app.ui.input_tstart.set_text("3")
    app.ui.input_tpriority.set_text("9")
    app.ui.input_troute.set_text("Cairo, Suez")
    app.add_custom_train()
    cfg7 = app.train_route_configs[7]
    assert (cfg7.start_delay, cfg7.priority, cfg7.color) == (180, 3, (255, 70, 70))
    cfg7.calls = {1: {"dwell": 9}}
    app.ui.input_troute.set_text("Cairo, Tanta")
    app.add_custom_train()
    assert app.train_route_configs[7].calls == {}
    app.ui.input_troute.set_text("Cairo")
    app.add_custom_train()
    assert "Error" in app.feedback_message
    app.ui.input_tid.set_text("x")
    app.add_custom_train()
    assert "Invalid" in app.feedback_message

    app.delete_selected_train()
    assert "Select" in app.feedback_message
    app.selected_train = 7
    app.delete_selected_train()
    assert 7 not in app.train_route_configs

    app.toggle_simulation()
    assert app.engine.mode == "RUNNING"
    app.toggle_simulation()
    assert app.engine.mode == "EDITOR"
    app.train_route_configs.clear()
    app.toggle_simulation()
    assert "Add train" in app.feedback_message
    app.graph.add_station("Island", 0, 0)
    app.train_route_configs[1] = RouteConfig(1, ["Cairo", "Island"], (1, 1, 1))
    app.toggle_simulation()
    assert "No route" in app.feedback_message


def test_app_buttons_and_station_entry(app):
    for button, tab in [(app.ui.btn_tab_schedules, "SCHEDULES"), (app.ui.btn_tab_status, "STATS"),
                        (app.ui.btn_tab_table, "TABLE"), (app.ui.btn_tab_config, "CONFIG")]:
        press(app, button)
        assert app.active_tab == tab
    zoom = app.zoom
    press(app, app.ui.btn_zoom_in)
    press(app, app.ui.btn_zoom_out)
    assert app.zoom == pytest.approx(zoom)
    for button in (app.ui.btn_run, app.ui.btn_run, app.ui.btn_add_train, app.ui.btn_save_map,
                   app.ui.btn_current_trains, app.ui.btn_colors[1][0]):
        press(app, button)
    press(app, app.ui.btn_clear_trains)
    assert not app.train_route_configs
    press(app, app.ui.btn_scenario)
    press(app, app.ui.btn_random_map)

    app.ui.input_name.set_text("Newtown")
    app.ui.input_x.set_text("10")
    app.ui.input_y.set_text("20")
    app._handle_add_station()
    assert app.graph.has_station("Newtown")
    app.ui.input_x.set_text("ten")
    app._handle_add_station()
    assert "integers" in app.feedback_message


def test_app_events_and_main_loop(app):
    app.active_tab = "SCHEDULES"
    app.draw()
    rect, tid = app.train_list_rects[0]
    app._handle_mouse_down(click(rect.center), 360)
    assert app.selected_train == tid
    app._handle_mouse_down(click((20, 400), 3), 360)

    app.active_tab = "TABLE"
    pygame.event.clear()
    for event in (
        pygame.event.Event(pygame.VIDEORESIZE, w=1000, h=700, size=(1000, 700)),
        pygame.event.Event(pygame.MOUSEWHEEL, y=-2, x=0),
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(5, 500), button=1),
        pygame.event.Event(pygame.MOUSEMOTION, pos=(25, 510)),
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(25, 510), button=1),
        pygame.event.Event(pygame_gui.UI_DROP_DOWN_MENU_CHANGED, ui_element=None, text="GREEDY"),
    ):
        pygame.event.post(event)
    assert app.handle_events() is True
    assert app.width == 1000 and app.table_scroll_y == -48 and not app.map_handler.is_dragging_map

    for event in (
        pygame.event.Event(pygame_gui.UI_DROP_DOWN_MENU_CHANGED, ui_element=app.ui.drop_algo, text="GREEDY"),
        pygame.event.Event(pygame_gui.UI_HORIZONTAL_SLIDER_MOVED, ui_element=app.ui.slider_speed, value=3),
        pygame.event.Event(pygame_gui.UI_BUTTON_PRESSED, ui_element=app.ui.btn_tab_config),
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0, unicode="\r", scancode=40),
    ):
        pygame.event.post(event)
    app.active_tab = "CONFIG"
    app.handle_events()
    assert app.engine.algorithm_name == "GREEDY"

    app.toggle_simulation()
    app.engine.sim_speed = 99.0
    frames = []
    original = app.draw

    def draw_then_quit():
        frames.append(app.engine.sim_time)
        original()
        pygame.event.post(pygame.event.Event(pygame.QUIT))

    app.draw = draw_then_quit
    with pytest.raises(SystemExit):
        app.run()
    assert frames[0] == 600  # Capped at ten steps of one minute per frame

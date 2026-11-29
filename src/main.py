import pygame
import random
import math
from Chain import Chain
from rope_optimizer import generate_base_layout
from minefield import Minefield
from SlimeObstacle import SlimeObstacle
from camera import Camera
from coin import Coin
from smart_blue_tentacle import SmartBlueTentacle
from smart_verlet_rope import SmartVerletRope
from MainMenu import MainMenu
from alert import FuzzyAlert, calculate_distance, calculate_velocity

NIGHT_BG = (14, 18, 24)
GRID = (24, 30, 38)
TEXT = (230, 235, 240)


def draw_night_ground(screen, camera, window_size):
    step = 100
    ox, oy = int(camera.offset.x) % step, int(camera.offset.y) % step
    for x in range(-ox, window_size[0], step):
        pygame.draw.line(screen, GRID, (x, 0), (x, window_size[1]))
    for y in range(-oy, window_size[1], step):
        pygame.draw.line(screen, GRID, (0, y), (window_size[0], y))


def draw_insertion(screen, rect):
    pygame.draw.rect(screen, (30, 70, 40), rect, border_radius=6)
    pygame.draw.rect(screen, (90, 220, 120), rect, 2, border_radius=6)
    font = pygame.font.SysFont(None, 22)
    label = font.render("INSERTION", True, (150, 255, 170))
    screen.blit(label, label.get_rect(center=rect.center))


def draw_helipad(screen, rect):
    center = rect.center
    radius = max(rect.width, rect.height) // 2 + 10
    pygame.draw.circle(screen, (40, 44, 52), center, radius)
    pygame.draw.circle(screen, (240, 200, 60), center, radius, 3)
    font = pygame.font.SysFont(None, 48)
    label = font.render("H", True, (240, 240, 240))
    screen.blit(label, label.get_rect(center=center))


def draw_safe_path(screen, camera, optimizer, width=3):
    """Debug view (P key): the safe route the GA's BFS check found."""
    if not optimizer or len(optimizer.best_path) < 2:
        return
    points = [camera.apply(pygame.Vector2(optimizer.cell_center(c))) for c in optimizer.best_path]
    pygame.draw.lines(screen, (80, 200, 255), False, points, width)

def display_message(screen, message, color, window_size):
    font = pygame.font.SysFont(None, 55)
    text = font.render(message, True, color)
    text_rect = text.get_rect(center=(window_size[0] / 2, window_size[1] / 2))
    screen.blit(text, text_rect)

def generate_world_content(num_slimes):
    return [SlimeObstacle((random.randint(100, 3100), random.randint(100, 2300)), 30, 20) 
            for _ in range(num_slimes)]

def generate_layout(world_size, num_of_ropes, num_minefields, start_area, end_area):
    rope_genes, mine_genes, optimizer = generate_base_layout(
        world_size, num_of_ropes, num_minefields, start_area, end_area)
    print(f"Base layout: {optimizer.generations_run} generations in {optimizer.elapsed:.2f}s, "
          f"coverage {optimizer.best_details['coverage']:.0%}, safe route {len(optimizer.best_path)} cells")
    ropes = [SmartVerletRope((x, y), points, length) for (x, y, length, points) in rope_genes]
    minefields = [Minefield(x, y, radius) for (x, y, radius) in mine_genes]
    return ropes, minefields, optimizer

def generate_blue_tentacles(world_size, num_of_tentacles):
    return [SmartBlueTentacle((random.randint(100, 3100), random.randint(100, 2300)), 
            points=5, segment_length=40) for _ in range(num_of_tentacles)]

def initialize_game(difficulty_settings, window_size, world_size, start_area, end_area):
    num_of_ropes = difficulty_settings['num_ropes']
    num_of_slimes = difficulty_settings['num_slimes']
    num_of_blue_tentacles = difficulty_settings['num_tentacles']
    num_of_minefields = difficulty_settings.get('num_minefields', max(4, num_of_ropes // 6))
    
    slimes = generate_world_content(num_of_slimes)
    chain_start_pos = (1600, 2300)
    chain = Chain(chain_start_pos, 5, 20, math.pi / 4)
    ropes, minefields, optimizer = generate_layout(
        world_size, num_of_ropes, num_of_minefields, start_area, end_area)
    blue_tentacles = generate_blue_tentacles(world_size, num_of_blue_tentacles)
    coin = Coin((1650, 2300), follow_distance=20)
    
    return slimes, chain, ropes, blue_tentacles, coin, minefields, optimizer

def main():
    pygame.init()
    window_size = (800, 600)
    world_size = (3200, 2400)
    screen = pygame.display.set_mode(window_size)
    pygame.display.set_caption("Operation Nightfall")
    
    # Initialize colors and areas
    background_color = NIGHT_BG
    start_area_color = (0, 255, 0)
    end_area_color = (0, 0, 255)
    start_area = pygame.Rect(1400, 2350, 200, 50)
    end_area = pygame.Rect(1500, 0, 100, 50)
    
    # Initialize game components
    clock = pygame.time.Clock()
    camera = Camera(window_size, world_size)
    main_menu = MainMenu(window_size)

    # Initialize Fuzzy Alert System
    alert_system = FuzzyAlert()
    
    # Initialize game states
    running = True
    game_over = False
    game_won = False
    game_started = False
    show_full_map = False
    show_path = False
    in_main_menu = True
    
    # Create UI buttons
    restart_button = pygame.Rect(window_size[0] // 4, window_size[1] // 2 + 50, 150, 50)
    menu_button = pygame.Rect(window_size[0] * 3 // 4 - 150, window_size[1] // 2 + 50, 150, 50)
    
    # Initialize game objects with default settings
    current_settings = main_menu.difficulty_settings.get_settings()
    slimes, chain, ropes, blue_tentacles, coin, minefields, optimizer = initialize_game(
        current_settings, window_size, world_size, start_area, end_area
    )

    while running:
        delta_time = clock.get_time() / 1000.0
        screen.fill(background_color)
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                
            if in_main_menu:
                action, settings = main_menu.handle_event(event)
                if action == 'PLAY':
                    in_main_menu = False
                    game_started = False
                    game_over = False
                    game_won = False
                    current_settings = settings
                    slimes, chain, ropes, blue_tentacles, coin, minefields, optimizer = initialize_game(
                        current_settings, window_size, world_size, start_area, end_area
                    )
            else:
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_m:
                        show_full_map = not show_full_map
                    if event.key == pygame.K_p:
                        show_path = not show_path
                        
                if event.type == pygame.MOUSEBUTTONDOWN:
                    mouse_pos = pygame.mouse.get_pos()
                    if game_over or game_won:
                        if restart_button.collidepoint(mouse_pos):
                            game_over = False
                            game_won = False
                            game_started = False
                            SmartVerletRope.clear_cache()
                            slimes, chain, ropes, blue_tentacles, coin, minefields, optimizer = initialize_game(
                                current_settings, window_size, world_size, start_area, end_area
                            )
                        elif menu_button.collidepoint(mouse_pos):
                            in_main_menu = True
                    elif not game_started:
                        mouse_world_pos = pygame.Vector2(event.pos) + camera.offset
                        if start_area.collidepoint(mouse_world_pos):
                            game_started = True

        if in_main_menu:
            main_menu.draw(screen)
        else:
            draw_night_ground(screen, camera, window_size)
            # Update visibility of game objects
            for tentacle in blue_tentacles:
                tentacle.is_visible = tentacle.is_in_view(camera, window_size)
            for rope in ropes:
                rope.is_visible = rope.is_in_view(camera, window_size)

            if show_full_map:
                # Draw full map view
                game_surface = pygame.Surface(world_size)
                game_surface.fill(background_color)
                for rope in ropes:
                    rope.draw(game_surface, camera)
                for field in minefields:
                    field.draw(game_surface, camera, show_all=True)
                if show_path:
                    draw_safe_path(game_surface, camera, optimizer, width=12)
                chain.draw(game_surface, camera)
                for slime in slimes:
                    slime.draw(game_surface, camera)
                for tentacle in blue_tentacles:
                    tentacle.draw(game_surface, camera)
                coin.draw(game_surface, camera)
                draw_insertion(game_surface, start_area)
                draw_helipad(game_surface, end_area)
                scaled_surface = pygame.transform.scale(game_surface, window_size)
                screen.blit(scaled_surface, (0, 0))
                display_message(screen, "Full Map View: Press M to Toggle", TEXT, window_size)
            else:
                if not game_started:
                    # Draw start screen
                    camera.update(pygame.Vector2(chain.joints[0]))
                    transformed_start_area = pygame.Rect(
                        camera.apply(pygame.Vector2(start_area.topleft)),
                        start_area.size
                    )
                    draw_insertion(screen, transformed_start_area)
                    display_message(screen, "Click the insertion point to deploy", TEXT, window_size)
                elif not game_over and not game_won:
                    # Update game state
                    camera.update(pygame.Vector2(chain.joints[0]))
                    mouse_world_pos = pygame.Vector2(pygame.mouse.get_pos()) + camera.offset
                    chain.update(mouse_world_pos)
                    chain_end = chain.joints[-1]
                    coin.update(chain)
                    
                    # Update game objects and check collisions
                    for rope in ropes:
                        rope.update(mouse_world_pos, chain_end)
                        if rope.check_collision_with_chain(chain):
                            game_over = True
                            
                    for slime in slimes:
                        slime.update(delta_time)
                        if slime.check_collision(chain):
                            game_over = True

                    for field in minefields:
                        if field.update(chain):
                            game_over = True
                            
                    for tentacle in blue_tentacles:
                        tentacle.update(chain, coin)
                        if tentacle.has_coin and tentacle.points[0].distance_to(chain.joints[0]) < 25:
                            coin.collected = True
                            tentacle.has_coin = False
                            
                    if end_area.collidepoint(chain_end) and coin.collected:
                        game_won = True

                    
                    # Update alert system
                    threats = []

                    # Check ropes (primary threat)
                    for rope in ropes:
                        if rope.is_visible:
                            dist = calculate_distance(
                                chain.joints[0],
                                rope.points[0]
                            )
                            if dist < 180:
                                threats.append((
                                    dist,
                                    calculate_velocity(rope),
                                    'rope'
                                ))

                    # Check tentacles (secondary threat)
                    for tentacle in blue_tentacles:
                        if tentacle.is_visible:
                            dist = calculate_distance(
                                chain.joints[0],
                                tentacle.points[0]
                            )
                            if dist < 180:
                                threats.append((
                                    dist,
                                    calculate_velocity(tentacle),
                                    'tentacle'
                                ))

                    # Update and draw alert overlay
                    alert_system.update_danger_level(threats)
                    alert_system.create_overlay(window_size)

                # Draw game objects
                chain.draw(screen, camera)
                for rope in ropes:
                    rope.draw(screen, camera)
                for slime in slimes:
                    slime.draw(screen, camera)
                for tentacle in blue_tentacles:
                    tentacle.draw(screen, camera)
                coin.draw(screen, camera)
                
                # Draw end area
                transformed_end_area = pygame.Rect(
                    camera.apply(pygame.Vector2(end_area.topleft)),
                    end_area.size
                )
                draw_helipad(screen, transformed_end_area)
                for field in minefields:
                    field.draw(screen, camera)
                if show_path:
                    draw_safe_path(screen, camera, optimizer)
                if game_started and not coin.collected and not game_over and not game_won:
                    hint = pygame.font.SysFont(None, 24).render("Objective: grab the intel, reach the helipad", True, TEXT)
                    screen.blit(hint, (16, window_size[1] - 30))

                # Draw alert overlay
                if not game_over and not game_won and game_started:
                    alert_system.draw(screen)

                # Handle game over state
                if game_over:
                    overlay = pygame.Surface(window_size, pygame.SRCALPHA)
                    overlay.fill((0, 0, 0, 128))
                    screen.blit(overlay, (0, 0))
                    display_message(screen, "Mission Failed", (255, 70, 70), 
                                 (window_size[0], window_size[1] - 100))
                    
                    # Draw UI buttons
                    pygame.draw.rect(screen, (200, 200, 200), restart_button, border_radius=10)
                    pygame.draw.rect(screen, (0, 0, 0), restart_button, 2, border_radius=10)
                    font = pygame.font.SysFont(None, 36)
                    restart_text = font.render("Restart", True, (0, 0, 0))
                    restart_text_rect = restart_text.get_rect(center=restart_button.center)
                    screen.blit(restart_text, restart_text_rect)
                    
                    pygame.draw.rect(screen, (200, 200, 200), menu_button, border_radius=10)
                    pygame.draw.rect(screen, (0, 0, 0), menu_button, 2, border_radius=10)
                    menu_text = font.render("Main Menu", True, (0, 0, 0))
                    menu_text_rect = menu_text.get_rect(center=menu_button.center)
                    screen.blit(menu_text, menu_text_rect)
                    
                elif game_won:
                    overlay = pygame.Surface(window_size, pygame.SRCALPHA)
                    overlay.fill((0, 0, 0, 128))
                    screen.blit(overlay, (0, 0))
                    display_message(screen, "Intel Secured!", (90, 230, 120), 
                                 (window_size[0], window_size[1] - 100))
                    
                    # Draw UI buttons
                    pygame.draw.rect(screen, (200, 200, 200), restart_button, border_radius=10)
                    pygame.draw.rect(screen, (0, 0, 0), restart_button, 2, border_radius=10)
                    font = pygame.font.SysFont(None, 36)
                    restart_text = font.render("Play Again", True, (0, 0, 0))
                    restart_text_rect = restart_text.get_rect(center=restart_button.center)
                    screen.blit(restart_text, restart_text_rect)
                    
                    pygame.draw.rect(screen, (200, 200, 200), menu_button, border_radius=10)
                    pygame.draw.rect(screen, (0, 0, 0), menu_button, 2, border_radius=10)
                    menu_text = font.render("Main Menu", True, (0, 0, 0))
                    menu_text_rect = menu_text.get_rect(center=menu_button.center)
                    screen.blit(menu_text, menu_text_rect)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()

if __name__ == "__main__":
    main()
# shared timeline (frames @ 24 fps) for ug.py animation and ug_audio.py
FPS = 24; END = 576
HOOK = (0, 36)          # lifted lid opens a bit more, glowing pool below
GRAB = (36, 48)         # untouched grass, tweezers come down and grab the edge
LIFT = (48, 66)         # lid swings open
CARRY = (66, 80)        # tweezers carry the lid away (out of frame)
DIG_R = (80, 120)       # dirt goes down to the room floor
DIG_P = (120, 146)      # pool pit
WALLS = (150, 228)      # bricks row by row
RIM = 228
SHELL = 234
TILES = (238, 318)      # mosaic tiles one by one
COPING = (318, 332)
PLANKS = (332, 366)
STAIRS = (366, 388)
RAIL = 388
FURN = [("07_rug", 390), ("07_sofa_base", 393), ("07_sofa_seat_a", 396), ("07_sofa_seat_b", 398), ("07_sofa_back", 400),
        ("07_sofa_arm_a", 402), ("07_sofa_arm_b", 403), ("07_pillow_0", 405), ("07_pillow_1", 406), ("07_pillow_2", 407),
        ("07_table", 409), ("07_books", 411), ("08_floorlamp", 412), ("08_floorlamp_shade", 414),
        ("08_sconce_0", 395), ("08_sconce_1", 397), ("08_sconce_2", 399), ("08_sconce_3", 401),
        ("07_plant_a", 415), ("07_plant_b", 417), ("07_plant_c", 419), ("07_lounger", 410), ("07_towel", 413),
        ("07_slide", 420), ("07_slide_ladder", 421), ("04_ladder", 416)]
WATER = (396, 430)
NIGHT = (432, 528)
CLOSE = (528, 576)
LID_CLOSED_LINE = 30.0   # lid angle at the very end == frame 0 (loop)
LID_HOOK_END = 55.0
LID_OPEN = 100.0

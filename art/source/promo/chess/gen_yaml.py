#!/usr/bin/env python3
"""FastH3 yaml configs for the chess short ("Every chess move was a real battle").
Usage: gen_yaml.py OUTDIR [take1,take2,...]  -> OUTDIR/<take>.yaml   (render: runner.sh + fl2va.py)

Team colours (the brief's hard rule): the hero is BLUE with a GOLD rampant lion (the logo and the
in-game player banner img/herald_lion.png); the enemy is RED with three gold lions (herald_lions3.png).
A world block that mentions red bleeds red into blue ranks (see ../gen_yaml.py), so blue-only shots
use WB, red-only shots use WR, and only the board scene, where both kings sit, names both.
"""
import os, sys

FILM = ("Live-action 35mm film, photorealistic, England in the year 1380, fine film grain, anamorphic lens, "
        "shallow depth of field. No text, no modern objects.")
# the hall: both kings at the board
WK = ("Night, a great stone hall lit only by candles and a hearth fire. The blue king wears a gold crown and a royal blue "
      "surcoat embroidered with a gold rampant lion over mail, a dark beard. The red king wears a gold crown and a deep red "
      "surcoat with three gold lions over mail, a grey beard. A heavy carved wooden chessboard with real wooden chess pieces: "
      "pale boxwood pieces and dark walnut pieces. " + FILM)
# One subject per shot: c_red (WK names both kings) cut at 2.0 s to an invented second shot of the grey
# king in a BLUE lion surcoat. The close-ups and inserts name only what is in frame.
HALL = "Night, a great stone hall lit only by candles and a hearth fire. "
WKB = (HALL + "The king wears a gold crown and a royal blue surcoat embroidered with a gold rampant lion over mail, a dark "
       "beard, a fur-trimmed cloak. A heavy carved wooden chessboard with pale boxwood pieces in front of him. One single "
       "continuous shot, no cuts. " + FILM)
WBD = (HALL + "A heavy carved wooden chessboard of light oak and dark walnut squares with real, solid wooden chess pieces in "
       "the classic shapes: pale boxwood pieces and dark walnut pieces. Only hands and sleeves are seen, never faces. One "
       "single continuous shot, no cuts. " + FILM)
# blue only (never says red)
WB = ("Every soldier wears the same royal blue surcoat with a gold rampant lion over mail and plate, steel kettle helmets "
      "and blue heater shields with a gold lion; every banner is royal blue with a gold rampant lion. " + FILM)
# red only (never says blue)
WR = ("Every soldier wears the same deep red surcoat with three gold lions over mail, steel helmets, red shields; every "
      "banner is red with three gold lions. " + FILM)
WN = FILM
VERT = "Vertical 9:16 portrait composition for a phone screen, tall frame. "

# name: (frames, seed, body, world)   frames = 17n+5 at 24 fps, and FL2VA only accepts 124..362 (124 = 5.2 s, 141 = 5.9 s)
# keyframes (Codex, art/source/promo/chess/prompts/) live in ~/fasth3_chess/keys; the queue line names them.
LOCK = "Locked-off camera, steady, no cuts. "
TAKES = {
    "t_fl": (124, 1, "[Shot 1] Inside a war tent at night lit by candles. A bearded king with a gold crown leans over a wooden "
             "table and pushes a marker across a map. Slow push in. Sound: crackling fire.", WN),
    # ---- the hall (first frame only) ----
    "c_hall": (124, 2101, "[Shot 1] A great stone hall at night. Two kings sit facing each other across a heavy wooden chessboard, "
               "perfectly still and silent, studying the board; candle flames flicker and the hearth fire glows behind them; the "
               "blue king slowly lowers his hand from his chin. Very slow push in toward the board. Nobody speaks. Grave, tense. "
               "Sound: a crackling fire, a quiet hall.", WK),
    # c_hall: the 2:3 keyframe cover-cropped to 9:16 put both kings on the frame edges and the push-in
    # carried them out by 2.9 s; k_hall2 is recomposed narrower, and the camera barely moves
    "c_hall2": (124, 2102, "[Shot 1] A great stone hall at night. Two kings sit facing each other across a heavy wooden chessboard, "
                "perfectly still and silent, studying the board; candle flames flicker and the hearth fire glows behind them; the "
                "blue king slowly lowers his hand from his chin. Static camera on a tripod, almost no camera movement, only the "
                "slightest drift forward. Nobody speaks. Grave, tense. Sound: a crackling fire, a quiet hall.", WK),
    "c_red": (124, 2201, "[Shot 2] Close-up of the red king at the chessboard. He slowly lifts his eyes from the board and fixes a cold, "
              "patient stare across the table at his opponent; his lips stay closed; the candle flames flicker over his face. Very slow "
              "push in. Silent and menacing. Sound: a crackling fire.", WK),
    "c_blue": (124, 2301, "[Shot 3] Close-up of the blue king at the chessboard. He lowers his hand from his chin, raises his eyes from "
               "the board with grim resolve, and reaches forward toward his pieces; his lips stay closed. Candlelight flickers on his "
               "face. Very slow push in. Sound: a crackling fire.", WKB),
    # ---- board inserts (first + last frame) ----
    "c_pawn": (124, 2401, "[Shot 4] Macro insert on the chessboard by candlelight. The blue king's hand pushes a pale wooden pawn "
               "forward two squares across the board, sets it down firmly and releases it. " + LOCK + "Sound: the heavy wooden knock "
               "of the chess piece.", WBD),
    "c_knight": (124, 2501, "[Shot 5] Macro insert on the chessboard by candlelight. The red king's hand lifts a dark wooden knight, "
                 "carries it forward toward the camera and sets it down hard in the middle of the board. " + LOCK + "Sound: the "
                 "heavy wooden knock of the chess piece.", WBD),
    "c_bishop": (124, 2601, "[Shot 6] High view of the chessboard by candlelight. The blue king's hand slides a pale wooden bishop "
                 "along a long diagonal across the board, from the lower left to the upper right, and stops it. " + LOCK + "Sound: "
                 "wood sliding on wood, a knock.", WBD),
    "c_capture": (124, 2701, "[Shot 7] Macro insert at board level by candlelight. The red king's hand brings a dark wooden knight "
                  "down onto the square of a pale wooden pawn and knocks the pale pawn over; the pawn falls on its side and rolls "
                  "to the edge of the board. " + LOCK + "Sound: a sharp wooden clack, a piece clattering.", WBD),
    "c_rook": (124, 2801, "[Shot 8] Macro insert low on the chessboard by candlelight. The blue king's hand slides a pale wooden rook "
               "straight forward along the file several squares, away from the camera, and lets go. " + LOCK + "Sound: wood "
               "sliding on wood, a solid knock.", WBD),
    "c_mate": (124, 2901, "[Shot 9] Macro insert at board level by candlelight. The blue king's hand sets the pale wooden queen down "
               "diagonally in front of the dark wooden king and lifts away. The dark king stands trapped. " + LOCK + "Sound: one "
               "heavy wooden knock, then silence.", WBD),
    "c_topple": (124, 3001, "[Shot 10] Extreme macro at board level, very shallow focus, candlelight. The dark wooden king slowly "
                 "tilts, wobbles and topples over onto its side on the chessboard, and lies still. High-speed slow motion. " + LOCK +
                 "Sound: a hollow wooden clatter.", WBD),
    # ---- the war (first frame, plus a last frame for the fall) ----
    "w_shield": (124, 3101, "[Shot 11] Dawn mist over a muddy field. The blue shield wall advances steadily away from the camera in "
                 "step, shields locked, spears up, the blue banner with the gold lion swaying above them; the camera follows low "
                 "behind them. Sound: marching feet, clinking mail, a war drum.", WB),
    "w_cav": (124, 3201, "[Shot 12] High-speed slow motion, camera low at ground level in the misty field. The red knights on "
              "warhorses gallop straight at the camera, lances lowered, mud and water flying from the hooves, the red banner "
              "streaming. Sound: thundering hooves.", WR),
    "w_volley": (124, 3301, "[Shot 13] Behind a line of blue longbowmen on a grassy rise at full draw. On command they loose together: "
                 "the arrows leave the bows point first and fly up and away from the camera into the sky toward the distant enemy "
                 "in the valley, a dark cloud of arrows rising. Slow motion. Sound: the thrum of bowstrings, whistling arrows.", WB),
    "w_fall": (124, 3401, "[Shot 14] High-speed slow motion in the mud and smoke of battle. A man-at-arms in a royal blue surcoat "
               "with a gold lion is struck by the shield of a soldier in a red surcoat and falls backward into the mud, his shield "
               "dropping beside him. No blood. Sound: a heavy thud, a grunt, battle noise.", WN),
    "w_tower": (124, 3501, "[Shot 15] Low angle at the foot of a tall round stone guard tower on a castle wall. At the top the blue "
                "banner with the gold lion streams in the wind, and blue longbowmen at the battlements loose arrows outward and "
                "down, away from the camera, point first. Slow push up the tower. Sound: bowstrings, wind.", WB),
    "w_clash": (124, 3601, "[Shot 16] High-speed slow motion, tight shot in the thick of battle, dust and hard backlight. A man-at-arms "
                "in a royal blue surcoat with a gold lion drives his shield into a soldier in a red surcoat with three gold lions, "
                "who staggers back; mud and dust burst from the impact. No blood. Sound: a roar, the crash of shields.", WN),
    "w_burn": (124, 3701, "[Shot 17] Dusk. The enemy's great timber hall burns and collapses: the flaming roof caves in, burning "
               "beams fall, a huge burst of flame, sparks and embers swirls up into the dark blue sky, the burning red banners fall. "
               "No people. Slow push in, low angle. Sound: a roaring fire, crashing timber.", WN),
    "w_banner": (124, 3801, "[Shot 18] Golden dawn on a smoking hilltop after the battle. Low angle: the standard-bearer lifts the tall "
                 "royal blue banner with the gold rampant lion high; it unfurls and streams in the wind against the glowing sky, "
                 "and the soldiers behind him raise their swords and cheer. Slow push in. Triumphant. Sound: a cheer, wind in the "
                 "cloth.", WB),
}

TEMPLATE = """generator:
  model_path: /home/nathanaelguitar/Downloads/FastH3-local
  engine:
    num_gpus: 1
    use_fsdp_inference: false
    parallelism:
      tp_size: 1
      sp_size: 1
    offload:
      dit: false
      dit_layerwise: false
      text_encoder: true
      vae: true
      pin_cpu_memory: true
      lazy_module_load: true
    compile:
      enabled: false
      vae_enabled: true
  pipeline:
    experimental:
      attention_backend: VIDEO_SPARSE_ATTN_H3
      VSA_sparsity: 0.9
      VSA_tile_size: 64
      inference_torch_compile: true
      vae_parallel_decode: true
      vae_parallel_decode_strategy: gather
request:
  prompt: >-
    {prompt}
  negative_prompt: ""
  sampling:
    seed: {seed}
    height: 1344
    width: 768
    num_frames: {frames}
    fps: 24
    num_inference_steps: 5
    guidance_scale: 1.0
    batch_cfg: false
  output:
    output_path: {out}/out/{name}/
    save_video: true
    return_frames: false
"""

if __name__ == "__main__":
    OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(TAKES)
    for name in only:
        frames, seed, body, world = TAKES[name]
        assert (frames - 5) % 17 == 0 and frames <= 345, name
        prompt = " ".join(("integrated_multimodal_description: " + VERT + body + " " + world).split())
        open(os.path.join(OUT, name + ".yaml"), "w").write(TEMPLATE.format(prompt=prompt, seed=seed, frames=frames, name=name, out=os.path.abspath(OUT)))
        print(name, frames, seed)

# Grumbo, a bog ogre pet

**Intent:** a funny two-legged desktop pet. An original character: plum-blue skin, huge nose, one crooked tusk, pot belly,
shoulder mushrooms, striped shorts, tiny bowler hat. Stylized, silent.

**Approaches considered:** extend the engine (chosen: window, dragging and menu are reused); a separate program (duplicates them);
2D sprites (would not match the 3D pets).

**How:** `bake.py` sculpts the model from distance fields, paints it, and bakes every motion to a clip. The 28 bones are kept:
front legs are arms; the tail bones are hat, jaw, belly and brow. Clips, hat/eye/belly channels and effect cues go in an optional
`GAGS` block at the end of the pet file, so the dog and cat files stay valid. `rottie.c` plays the clips and draws the effects.

**Triggers:** body tap = random gag; head tap = bashful giggle; double tap = big show; drag = tantrum; drop = faceplant;
left alone = scratch, sneeze, trip, nap and others.

**Checks:** `make check`, plus looking at rendered frames of every clip.

# Window / engine configuration for the 3D Tower Climb Prototype.
# Loaded by main.py before ShowBase starts. (window-title and win-size are also applied
# from the constants in main.py so all tuning lives in one place.)

show-frame-rate-meter true

# Smooth edges on the solid-colored procedural geometry.
framebuffer-multisample 1
multisamples 4

# No audio is used; load the null audio library so no device is opened.
audio-library-name null

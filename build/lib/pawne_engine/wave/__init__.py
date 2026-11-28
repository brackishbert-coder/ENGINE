"""Wave engine.

A coupled, D-dimensional wave on a string is simulated first. Its crests hit
two walls; each hit winds a ratchet; a full ratchet releases on the next bar
line after one beat of digital silence (The Rest), and the release turns the
view to a new pair of dimensions. The same simulation drives the pen (the GIF,
drawn with the pen module) and the sound (one sung voice per
dimension). See README.md for every input and output.
"""
__version__ = "1.0.0"

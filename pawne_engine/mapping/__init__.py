# HIGH-LEVEL, OUT-OF-SYSTEM WORK
"""The map engine with acoustics. A map is places (points), roads (links), walls (line segments) and movers (things that walk
routes). Sound sources sit at places or ride movers; a listener walks a route. What the listener hears follows from the map:
  distance      the farther the source, the quieter (inverse distance)
  travel time   sound crosses the map at a fixed speed, so far sources arrive late (and a moving source slides in pitch)
  air           distance rolls off the high notes
  walls         a wall between source and listener cuts the level and the high notes
  stereo        the source's side, as seen from the way the listener is facing, sets left and right
Units are metres and seconds. Only numpy is needed.
"""
from .world import MapWorld, Mover, Source, route_points
from .acoustics import hear, listen_along

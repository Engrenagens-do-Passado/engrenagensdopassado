#include "platform/dreamcast/DreamcastAuthoredFrame.hpp"
#include "platform/dreamcast/DreamcastInputBackend.hpp"
#include "platform/dreamcast/DreamcastRasterRenderer.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>

#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/Siege.cs"
#undef const
#undef class
#undef sealed
#undef public

using namespace helengine::dreamcast;
using Engrenagens::Siege;
#include "dc_pad.inc"
#include "dc_scene.inc"

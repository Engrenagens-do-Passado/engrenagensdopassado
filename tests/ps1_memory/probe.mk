# Standalone diagnostic. No playable assets, game image or shared runtime changes.
override SRCS := game/tests/ps1_memory/probe.cpp src/platform/ps1/Ps1Video.cpp src/platform/ps1/modules/Ps1DiscStream.cpp
LDFLAGS += -Wl,--defsym=RAM_SIZE=0x800000
override EXTRA_LDSCRIPT = game/native/dev8.ld
include Makefile
LIBRARIES += $(shell $(CC) -print-libgcc-file-name)
$(call ps1_objects,game/tests/ps1_memory/probe.cpp): CPPFLAGS += -O3
$(call ps1_objects,game/tests/ps1_memory/probe.cpp): game/tests/ps1_memory/pages.hpp game/native/stream_pages.inc
$(call ps1_objects,game/tests/ps1_memory/probe.cpp): src/platform/ps1/modules/Ps1StreamPages.hpp
$(call ps1_objects,game/tests/ps1_memory/probe.cpp): src/platform/ps1/memory/Ps1RecordPool.hpp
out/helengine_ps1.elf: game/native/dev8.ld

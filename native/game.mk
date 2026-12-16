# Use the platform's external objects, linker, PSYQo flags and image writer.
override SRCS := game/native/bastiao.cpp src/platform/ps1/Ps1Video.cpp src/platform/ps1/rendering/Ps1FrameContext.cpp \
    src/platform/ps1/rendering/Ps1RasterRenderer.cpp archive.s
ifeq ($(STEPS),1)
override SRCS += src/platform/ps1/video/Ps1HvidAudio.cpp
endif
ifeq ($(OBS),1)
CPPFLAGS += -DENG_OBS=1
endif
# Bind the SDK's RAM_SIZE symbol before its primary linker script is parsed.
ifeq ($(DEV8),1)
LDFLAGS += -Wl,--defsym=RAM_SIZE=0x800000
override EXTRA_LDSCRIPT = game/native/dev8.ld
endif
include Makefile
ifeq ($(STEPS),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_STEPS=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/intro.inc game/native/steps.inc game/native/path.inc game/native/steps_audio.inc
$(call ps1_objects,src/platform/ps1/video/Ps1HvidAudio.cpp): CPPFLAGS += -O3
endif
ifeq ($(INTRO),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_INTRO=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/intro.inc
endif
# The platform's frame overlay formats 64-bit HSync totals on the R3000A.
LIBRARIES += $(shell $(CC) -print-libgcc-file-name)
ifeq ($(OBS),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/obs.inc game/native/prison.inc game/native/dom.inc
endif
$(call ps1_objects,game/native/bastiao.cpp): game/codebase/Siege.cs
ifeq ($(DEV8),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_DEV8=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/dev8.inc
out/helengine_ps1.elf: game/native/dev8.ld
ifeq ($(MARCUS),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_MARCUS=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/marcus.inc game/native/courtyard.inc game/codebase/Walk.cs
endif
ifeq ($(MENU),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_MENU=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/menu.inc
endif
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -O3
$(call ps1_objects,archive.s): archive.bin

# Use the platform's external objects, linker, PSYQo flags and image writer.
override SRCS := game/native/bastiao.cpp src/platform/ps1/Ps1Video.cpp src/platform/ps1/rendering/Ps1FrameContext.cpp \
    src/platform/ps1/rendering/Ps1RasterRenderer.cpp archive.s
ifeq ($(CAMPAIGN),1)
override MENU := 1
override STEPS := 1
override MARCUS := 1
override OBS := 1
CPPFLAGS += -DENG_CAMPAIGN=1 -Ithird_party/nugget
override SRCS += src/platform/ps1/modules/Ps1DiscStream.cpp src/platform/ps1/video/Ps1HvidPlayer.cpp \
    src/platform/ps1/video/Ps1HvidVideo.cpp third_party/nugget/bsdec/bsdec.c third_party/nugget/common/crt0/clz.c
endif
ifeq ($(HALL),1)
ifneq ($(DEV32)$(STEPS)$(OBS)$(MARCUS),1111)
$(error HALL requires the 32 MiB autonomous block tour)
endif
CPPFLAGS += -DENG_HALL=1
ifeq ($(HALL_VERIFY),1)
CPPFLAGS += -DENG_HALL_VERIFY=1
endif
ifeq ($(HALL_CD),1)
CPPFLAGS += -DENG_HALL_STREAM=1
override SRCS += src/platform/ps1/modules/Ps1DiscStream.cpp
endif
else ifneq ($(filter 1,$(STEPS) $(MENU)),)
override SRCS += src/platform/ps1/video/Ps1HvidAudio.cpp
endif
ifeq ($(OBS),1)
CPPFLAGS += -DENG_OBS=1
endif
# Keep the executable, stack, system heap and DMA buffers below 8 MiB.
# Only the CPU arena in the isolated emulator can use the upper 24 MiB.
ifeq ($(DEV32),1)
CPPFLAGS += -DENG_DEV32=1
endif
# Bind the SDK's RAM_SIZE symbol before its primary linker script is parsed.
ifeq ($(DEV8),1)
LDFLAGS += -Wl,--defsym=RAM_SIZE=0x800000
override EXTRA_LDSCRIPT = game/native/dev8.ld
endif
include Makefile
ifeq ($(CAMPAIGN),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/campaign.inc
$(call ps1_objects,third_party/nugget/bsdec/bsdec.c src/platform/ps1/video/Ps1HvidPlayer.cpp src/platform/ps1/video/Ps1HvidVideo.cpp): CPPFLAGS += -O3
endif
ifeq ($(HALL),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/hall_tour.inc
ifeq ($(HALL_CD),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/hall_stream.inc game/native/stream_pages.inc
endif
endif
ifeq ($(STEPS),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_STEPS=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/intro.inc game/native/steps.inc game/native/path.inc game/native/steps_audio.inc
endif
ifneq ($(filter 1,$(STEPS) $(MENU)),)
$(call ps1_objects,src/platform/ps1/video/Ps1HvidAudio.cpp): CPPFLAGS += -O3
endif
ifeq ($(INTRO),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_INTRO=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/intro.inc
endif
ifneq ($(filter 1,$(INTRO) $(STEPS)),)
ifneq ($(HALL),1)
$(call ps1_objects,game/native/bastiao.cpp): game/codebase/CampaignOpening.cs game/native/intro_layout.inc game/native/intro_motion.inc game/native/intro_overlay.inc
endif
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
$(call ps1_objects,game/native/bastiao.cpp): game/native/menu.inc game/native/menu_audio.inc src/platform/ps1/audio/Ps1SpuStereoBank.hpp
endif
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -O3
$(call ps1_objects,archive.s): archive.bin

# Use the platform's external objects, linker, PSYQo flags and image writer.
override SRCS := game/native/bastiao.cpp src/platform/ps1/Ps1Video.cpp src/platform/ps1/rendering/Ps1FrameContext.cpp \
    src/platform/ps1/rendering/Ps1RasterRenderer.cpp archive.s
ifeq ($(CAMPAIGN),1)
override MENU := 1
override STEPS := 1
override MARCUS := 1
override OBS := 1
ifeq ($(RETAIL_CAMPAIGN),1)
ifneq ($(DEV8)$(DEV32),00)
$(error Retail campaign must link for 2 MiB)
endif
CPPFLAGS += -DENG_RETAIL_CAMPAIGN=1 -DENG_RECYCLE_PACKETS=1 -DENG_PACKED_PLAYER=1 -DENG_STREAM_MOTION=1 -DENG_STEPS_FACE_BASE=1408
endif
CPPFLAGS += -DENG_CAMPAIGN=1 -DENG_COMPACT_INTRO=1 -Ithird_party/nugget
ifeq ($(TRACE_CAMERA),1)
CPPFLAGS += -DENG_TRACE_CAMERA=1
endif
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
ifeq ($(STEPS_CD),1)
ifneq ($(COMPACT)$(filter 1,$(CAMPAIGN)),1)
$(error STEPS_CD requires the standalone compact replay)
endif
STEPS_FACE_BASE ?= 1408
CPPFLAGS += -DENG_STEPS_STREAM=1 -DENG_STREAM_MOTION=1 -DENG_STEPS_FACE_BASE=$(STEPS_FACE_BASE)
override SRCS += src/platform/ps1/modules/Ps1DiscStream.cpp
endif
ifeq ($(STEPS_LOAD),1)
ifneq ($(STEPS_CD),1)
$(error STEPS_LOAD requires the compact scene CD)
endif
CPPFLAGS += -DENG_STEPS_LOAD=1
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
ifneq ($(filter 1,$(HALL_CD) $(COMPACT) $(CAMPAIGN)),)
$(call ps1_objects,game/native/bastiao.cpp): src/platform/ps1/modules/Ps1StreamPages.hpp
endif
ifeq ($(STEPS_CD),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/steps_stream.inc game/native/motion_blocks.inc src/platform/ps1/modules/Ps1DiscStream.hpp src/platform/ps1/rendering/Ps1FramePages.hpp
endif
ifeq ($(STEPS_LOAD),1)
$(call ps1_objects,game/native/bastiao.cpp): game/tests/ps1_memory/steps_load.inc src/platform/ps1/memory/Ps1RecordPool.hpp
endif
ifeq ($(CAMPAIGN),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/campaign.inc game/native/intro_upload.inc game/native/stream_pages.inc src/platform/ps1/animation/Ps1Delta16.hpp
ifeq ($(RETAIL_CAMPAIGN),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/campaign_retail.inc game/native/steps_compact.inc game/native/motion_blocks.inc src/platform/ps1/rendering/Ps1Indexed16.hpp src/platform/ps1/rendering/Ps1FramePages.hpp
endif
$(call ps1_objects,third_party/nugget/bsdec/bsdec.c src/platform/ps1/video/Ps1HvidPlayer.cpp src/platform/ps1/video/Ps1HvidVideo.cpp): CPPFLAGS += -O3
endif
ifeq ($(HALL),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/hall_tour.inc
ifeq ($(HALL_CD),1)
$(call ps1_objects,game/native/bastiao.cpp): game/native/hall_stream.inc game/native/stream_pages.inc
endif
endif
RECYCLE ?= $(COMPACT)
ifeq ($(CYCLE_BENCH),1)
ifneq ($(COMPACT)$(STEPS_VERIFY),11)
$(error CYCLE_BENCH requires fixed compact Steps)
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_CYCLE_BENCH=1
$(call ps1_objects,game/native/bastiao.cpp): game/tests/ps1_memory/pose_cycles.inc
endif
ifeq ($(COMPACT),1)
ifneq ($(DEV32)$(STEPS)$(HALL)$(RECYCLE),1101)
$(error COMPACT requires 32 MiB Steps with packet recycling)
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_COMPACT_INTRO=1 -DENG_PACKED_PLAYER=1
$(call ps1_objects,game/native/bastiao.cpp): src/platform/ps1/animation/Ps1Delta16.hpp
$(call ps1_objects,game/native/bastiao.cpp): src/platform/ps1/rendering/Ps1Indexed16.hpp game/native/steps_compact.inc
$(call ps1_objects,game/native/bastiao.cpp): game/native/intro_upload.inc game/native/stream_pages.inc
endif
ifeq ($(STEPS),1)
ifeq ($(RECYCLE),1)
ifneq ($(DEV32)$(HALL),10)
$(error RECYCLE requires the 32 MiB campaign)
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_RECYCLE_PACKETS=1
endif
ifeq ($(STEPS_VERIFY),1)
ifneq ($(DEV32)$(HALL),10)
$(error STEPS_VERIFY requires a full development campaign)
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_STEPS_VERIFY=1
endif
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_STEPS=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/intro.inc game/native/steps.inc game/native/path.inc game/native/steps_audio.inc
$(call ps1_objects,game/native/bastiao.cpp): game/native/path_motion.inc game/native/steps_glyphs.inc game/native/steps_prompt.inc
ifneq ($(HALL),1)
$(call ps1_objects,game/native/bastiao.cpp): src/platform/ps1/Ps1DualShock.hpp
endif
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
$(call ps1_objects,game/native/bastiao.cpp): game/native/obs.inc game/native/obs_motion.inc game/native/prison.inc game/native/dom.inc game/native/steps_scene.inc
endif
$(call ps1_objects,game/native/bastiao.cpp): game/codebase/Siege.cs game/native/bastiao_world.inc game/native/bastiao_camera.inc game/native/bastiao_font.inc game/native/bastiao_status.inc
ifeq ($(DEV8),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_DEV8=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/dev8.inc
out/helengine_ps1.elf: game/native/dev8.ld
endif
ifneq ($(filter 1,$(DEV8) $(RETAIL_CAMPAIGN)),)
ifeq ($(MARCUS),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_MARCUS=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/marcus.inc game/native/courtyard.inc game/codebase/Walk.cs game/native/steps_rig.inc game/native/steps_pose.inc game/native/steps_camera.inc
endif
ifeq ($(MENU),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -DENG_MENU=1
$(call ps1_objects,game/native/bastiao.cpp): game/native/menu.inc game/native/menu_audio.inc src/platform/ps1/audio/Ps1SpuStereoBank.hpp
endif
endif
# Keep the hot vertex transforms inline without duplicating the whole scene
# at -O3. The standalone replay is measured separately from the CD campaign.
ifneq ($(filter 1,$(STEPS_CD) $(RETAIL_CAMPAIGN)),)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -O2 -finline-limit=200 -fno-ipa-sra -fno-ipa-cp-clone
else ifeq ($(COMPACT),1)
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -O2 -finline-limit=200
else
$(call ps1_objects,game/native/bastiao.cpp): CPPFLAGS += -O3
endif
$(call ps1_objects,archive.s): archive.bin

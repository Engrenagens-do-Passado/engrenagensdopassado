// One PS1 session. Only the opening owns the GPU pages until its last frame.
// The supplied PC recording returns control after 3286 frames at 60 Hz.
constexpr int handoffTick=1643;
namespace cinematic {
#include "intro.inc"
}
namespace playing {
#include "marcus.inc"
#ifdef ENG_CAMPAIGN
namespace marcus {
#include "steps_hash.inc"
unsigned replayState;
}
#endif
}
namespace marcus {
namespace movie=cinematic::marcus;
namespace walk=playing::marcus;
#ifdef ENG_RECYCLE_PACKETS
movie::ScenePool uploadedTextures{};
movie::ScenePool loadedRooms{};
unsigned reclaimedGameplay(){
    return uploadedTextures.capacity-uploadedTextures.used+loadedRooms.capacity-loadedRooms.used;
}
#endif
#ifdef ENG_STEPS_STREAM
unsigned reservedSceneBytes=0;
template<class Pair> void packetStats(const char* phase,const Pair* pair,unsigned peak,unsigned dropped){
    const auto& a=pair->slots[0].faces;
    const auto& b=pair->slots[1].faces;
    ramsyscall_printf("ENG_FACE_BUDGET phase=%s peak=%u base=%u capacity=%u list_bytes=%u extra_a=%u extra_b=%u held=%u dropped=%u\n",
        phase,peak,a.InlineCapacity,a.Maximum,unsigned(sizeof(Pair)),a.PeakExtraBytes(),b.PeakExtraBytes(),
        a.ExtraBytes()+b.ExtraBytes(),dropped);
}
#endif
#include "steps_audio.inc"
Ps1EmbeddedAsset gameplay;
unsigned gameOffset;
bool playingNow=false,info=true,pulse=false;
#ifdef ENG_STEPS_STREAM
#include "steps_stream.inc"
#endif

#ifdef ENG_RECYCLE_PACKETS
// The synchronous SPU upload has released the first part of the bank.
// Keep the two lists alive in this prefix until the last cinematic GPU fence.
void reserveMovieFrames(){
    using Pair=movie::yard::room::FramePair;
    auto& source=stepsAudio::staging;
    auto* storage=source.take(sizeof(Pair));
    check(!(reinterpret_cast<uintptr_t>(storage)%alignof(Pair)));
    movie::yard::room::packets=new(storage) Pair;
    stepsAudio::reclaimRam();
    ramsyscall_printf("ENG_ARENA intro=%u upload_free=%u\n",
                      unsigned(sizeof(Pair)),source.capacity-source.used);
}

// Call after the previous ordering table drains and all blocking texture
// uploads complete. The rig header, mesh and poses remain live.
void reserveRoomFrames(){
    using Pair=walk::yard::room::FramePair;
#ifdef ENG_PACKED_PLAYER
    auto* storage=stepsAudio::staging.take(sizeof(Pair));
#else
    constexpr unsigned bytes=4*256*256*sizeof(uint16_t);
    static_assert(sizeof(Pair)<=bytes);
    auto* base=const_cast<uint8_t*>(gameplay.Data)+gameOffset+sizeof(walk::Header);
    check(!uploadedTextures.base && base+bytes==reinterpret_cast<const uint8_t*>(walk::vertices));
    uploadedTextures={base,0,bytes};
    auto* storage=uploadedTextures.take(sizeof(Pair));
#endif
    check(!(reinterpret_cast<uintptr_t>(storage)%alignof(Pair)));
    walk::yard::room::packets=new(storage) Pair;
    // In the development profile the patches have already been copied to
    // CPU-only RAM. The room pixels and palette no longer have a DMA reader.
    namespace room=walk::yard::room;
    auto* first=const_cast<uint8_t*>(gameplay.Data)+gameOffset+walk::playerBytes;
#ifndef ENG_RETAIL_CAMPAIGN
    check(reinterpret_cast<uintptr_t>(room::surfaces)==0x80800000u);
#endif
#ifdef ENG_STREAM_MOTION
    constexpr unsigned roomCount=1;
#else
    constexpr unsigned roomCount=2;
#endif
    check(!loadedRooms.base && first+roomCount*room::bytes+walk::dom::bytes==
          reinterpret_cast<const uint8_t*>(walk::obs::track));
#ifdef ENG_PACKED_PLAYER
    auto* tail=walk::preload::output;
    check(tail==reinterpret_cast<const uint8_t*>(walk::animation+
          walk::header->joints*walk::preload::liveRows) && tail<=first);
    const unsigned projected=walk::header->vertices*sizeof(walk::Projected);
    check(projected<=unsigned(first-tail) && !(reinterpret_cast<uintptr_t>(tail)%alignof(walk::Projected)));
    walk::viewPoints=reinterpret_cast<walk::Projected*>(tail);
    tail+=projected;
    const unsigned returned=unsigned(first-tail);
    loadedRooms={tail,0,(roomCount-1)*room::bytes+returned};
    walk::preload::output=nullptr;
    ramsyscall_printf("ENG_ARENA player_slot=%u player_tail=%u projected=%u room_offset=%u\n",
                      walk::preload::slot,returned,projected,walk::playerBytes);
#else
    loadedRooms={first,0,room::bytes};
#endif
    using Work=walk::dom::Work;
    auto* companion=loadedRooms.take(sizeof(Work));
    check(!(reinterpret_cast<uintptr_t>(companion)%alignof(Work)));
    walk::dom::work=new(companion) Work;
    ramsyscall_printf("ENG_ARENA first_room=%u companion_work=%u remaining=%u\n",
        loadedRooms.capacity,unsigned(sizeof(Work)),loadedRooms.capacity-loadedRooms.used);
#ifdef ENG_PACKED_PLAYER
    ramsyscall_printf("ENG_ARENA room=%u staging_used=%u opening_free=%u\n",
                      unsigned(sizeof(Pair)),stepsAudio::staging.used,movie::pool.capacity);
#else
    ramsyscall_printf("ENG_ARENA room=%u texture_free=%u opening_free=%u\n",
                      unsigned(sizeof(Pair)),bytes-uploadedTextures.used,movie::pool.capacity);
#endif
}
#endif

#ifndef ENG_RETAIL_CAMPAIGN
void load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset){
#ifdef ENG_STEPS_STREAM
    constexpr unsigned sceneBytes=sceneCd::movieBytes;
#elif defined(ENG_PACKED_PLAYER)
    constexpr unsigned sceneBytes=1616*1024;
#elif defined(ENG_COMPACT_INTRO)
    constexpr unsigned sceneBytes=1700*1024;
#else
    constexpr unsigned sceneBytes=3*1024*1024;
#endif
    check(block.Length>offset+sceneBytes+stepsAudio::bytes);
    gameplay={block.Data,block.Length-sceneBytes-stepsAudio::bytes};
    gameOffset=offset;
    const auto* sound=block.Data+gameplay.Length;
#ifdef ENG_PACKED_PLAYER
    static_assert(walk::preload::roomBytes==2*walk::yard::room::bytes+walk::dom::bytes);
#ifdef ENG_STEPS_STREAM
    check(gameplay.Length==offset+sizeof(sceneCd::Directory));
#else
    walk::preload::begin(block.Data+offset,gameplay.Length-offset);
#endif
#else
    const auto* stage=block.Data+offset+walk::playerBytes;
    if(stage[16]>=7){
        // Enter the hall directly. Only the ambient loop and contacts are
        // needed here. The movie and its stream are immediately reusable.
        movie::device=&gpu;
#ifdef ENG_RECYCLE_PACKETS
        movie::pool={const_cast<uint8_t*>(block.Data+block.Length-sceneBytes),0,sceneBytes};
#endif
        walk::load(gpu,gameplay,offset);
#ifdef ENG_RECYCLE_PACKETS
        reserveRoomFrames();
#endif
        walk::path::done=true;
        playingNow=true;
        using namespace stepsAudio;
        bank=*reinterpret_cast<const Bank*>(sound);
        check(bank.magic==stepsAudio::magic && bank.offset[5] && bank.offset[5]<bank.offset[6] &&
              bank.offset[6]<=bank.size && bank.size<=limit-base);
        psyqo::SPU::dmaWrite(base,sound+sizeof(Bank),bank.offset[5]);
        play(11,bank.offset[0],0x2400,1024);
        metrics::spuBytes=spuLive=base+bank.offset[5];
        metrics::reusableBytes=sceneBytes+stepsAudio::bytes+walk::yard::room::bytes;
#ifdef ENG_RECYCLE_PACKETS
        metrics::reusableBytes+=reclaimedGameplay();
#endif
        ramsyscall_printf("ENG_HALL audio=%u available=%u\n",metrics::spuBytes,metrics::reusableBytes);
        return;
    }
#endif
    movie::load(gpu,block,block.Length-sceneBytes);
    stepsAudio::load(sound);
#ifdef ENG_RECYCLE_PACKETS
    reserveMovieFrames();
#endif
#ifdef ENG_STEPS_STREAM
    sceneCd::prepare(gpu,block.Data+offset);
#endif
    metrics::spuBytes=stepsAudio::spuLive;
}
#endif

#ifdef ENG_CYCLE_BENCH
#include "../tests/ps1_memory/pose_cycles.inc"
#endif

void tick(int buttons,const Sample& s){
#ifdef ENG_STEPS_STREAM
    if(!sceneCd::advance())return;
#endif
    if(!playingNow){
        movie::tick(buttons,s);
        info=movie::info;
        pulse=movie::pulse;
        if(movie::cursor==0)ramsyscall_printf("ENG_STEPS start\n");
        if(movie::cursor>=0)replayTick=movie::cursor+1;
        if(movie::cursor<handoffTick){
#ifndef ENG_STEPS_VERIFY
            stepsAudio::movieTick(movie::cursor);
#elif defined(ENG_PACKED_PLAYER)
            // The fixed-cadence image comparison never consumes the score.
            stepsAudio::preloadPlayer(movie::cursor,stepsAudio::bank.stream);
#endif
            metrics::spuBytes=stepsAudio::spuLive;
            return;
        }

        // The last cinematic ordering table has drained and the opening slot is free.
        check(!movie::pool.used && !movie::count);
#ifdef ENG_STEPS_STREAM
        packetStats("intro",movie::yard::room::packets,movie::maximum,movie::dropped);
        sceneCd::handoff();
#endif
#ifdef ENG_RECYCLE_PACKETS
        // movie::tick has fenced the previous chain before closing its pool.
        auto*& pair=movie::yard::room::packets;
        using Pair=movie::yard::room::FramePair;
        pair->~Pair();
        stepsAudio::staging.pop(pair,sizeof(Pair));
        pair=nullptr;
        movie::yard::room::frame=nullptr;
#endif
#ifdef ENG_RETAIL_CAMPAIGN
        auto& gpu=*movie::device;
        auto* page=movie::pool.base;
        walk::preload::upload(gpu,page);
        for(unsigned i=0;i<walk::preload::poseCount;++i)
            walk::preload::advance(handoffTick,page,8192);
        walk::preload::roomIndex=walk::preload::readyPages;
#endif
        walk::load(*movie::device,gameplay,gameOffset);
#ifdef ENG_PACKED_PLAYER
        walk::preload::release();
#ifdef ENG_CYCLE_BENCH
        benchmarkCycles();
#endif
#endif
#ifdef ENG_RECYCLE_PACKETS
        reserveRoomFrames();
        metrics::reusableBytes=movie::pool.capacity+reclaimedGameplay();
#endif
        walk::info=info;
        if(walk::yard::room::mode==6){
            walk::motion.RecordedPassage=true;
            walk::padHash=2166136261u;
#ifdef ENG_CAMPAIGN
            walk::replayState=2166136261u;
#endif
            walk::obs::frame=0;
        }
#ifdef ENG_CAMPAIGN
        check(development::menu::flow.GiveControl(movie::cursor,handoffTick));
        ramsyscall_printf("ENG_FLOW opening=%d stage=%d\n",movie::cursor,development::menu::flow.stage);
#endif
        playingNow=true;
        ramsyscall_printf("ENG_STEPS handoff tick=%d available=%u dropped=%u\n",
                          handoffTick,metrics::reusableBytes,movie::dropped);
#ifndef ENG_STEPS_VERIFY
        stepsAudio::handoff();
#endif
    }
#ifndef ENG_STEPS_VERIFY
    const int oldPhase=walk::motion.Phase;
#endif
#if defined(ENG_OBS) && defined(ENG_TRACE_CAMERA)
    walk::traceInterest(false);
#endif
    const int pathTick=walk::path::elapsed;
#ifdef ENG_CAMPAIGN
    const int command=walk::obs::frame;
#endif
#ifdef ENG_STEPS_STREAM
    if(walk::obs::frame==walk::obs::ticks){
        packetStats("room",walk::yard::room::packets,walk::yard::peak,walk::dropped);
    }
#endif
    walk::tick(buttons&~Siege::Triangle,s);
    // A paused or finished replay holds the last camera sample. Never hold
    // a motor command across such a tick.
    bool feedback=!walk::paused && pathTick!=walk::path::elapsed;
#ifdef ENG_CAMPAIGN
    feedback=feedback && development::menu::settings.vibration;
#endif
    const unsigned small=feedback?walk::path::motorSmall:0;
    const unsigned large=feedback?walk::path::motorLarge:0;
    controller.SetVibration(small,large);
    static bool vibrating=false;
    if(vibrating!=bool(small || large)){
        vibrating=small || large;
        ramsyscall_printf("ENG_RUMBLE event=%d small=%u large=%u ready=%u\n",
            walk::path::eventFrame,small,large,unsigned(controller.Ready()));
    }
#ifndef ENG_STEPS_VERIFY
    stepsAudio::gameTick(oldPhase);
#endif
    metrics::spuBytes=stepsAudio::spuLive;
    if(walk::path::route==walk::path::Combat && walk::path::done){
        walk::motion.Block=true;
        // Keep the corridor and Dom alive until the shoulder camera clears
        // the frame at X=896. The hall is already visible from the passage.
        if(walk::motion.X>=1090*64 && (walk::yard::room::mode==2 || walk::yard::room::mode==6)){
            movie::device->waitChainIdle();
#ifdef ENG_RETAIL_CAMPAIGN
            const auto* next=movie::pool.base;
#elif defined(ENG_CAMPAIGN)
            // The campaign CD streams the hall into the dead Marcus texture pages.
            const auto* next=gameplay.Data+sizeof(walk::Header);
#elif defined(ENG_STEPS_STREAM)
            check(sceneCd::part==sceneCd::Done);
            const auto* next=gameplay.Data+gameOffset+walk::playerBytes;
#else
            const auto* next=gameplay.Data+gameOffset+walk::playerBytes+walk::yard::room::bytes;
#endif
            walk::yard::room::load(*movie::device,next);
#ifdef ENG_RETAIL_CAMPAIGN
            walk::dom::close();
            ramsyscall_printf("ENG_CAMPAIGN hall_enter tick=%u\n",replayTick);
#elif defined(ENG_RECYCLE_PACKETS)
            // The hall can no longer show the companion. Both upload slots
            // and the adjacent rig now form one continuous reusable range.
            namespace room=walk::yard::room;
            check(room::mode==8 && next==loadedRooms.base+loadedRooms.capacity);
            const unsigned before=loadedRooms.capacity-loadedRooms.used;
            auto* work=walk::dom::work;
            walk::dom::close();
            loadedRooms.pop(work,sizeof(*work));
            loadedRooms.capacity+=room::bytes+walk::dom::bytes;
            check(!loadedRooms.used);
            metrics::reusableBytes+=loadedRooms.capacity-before;
            ramsyscall_printf("ENG_ARENA rooms_free=%u returned=%u\n",
                              loadedRooms.capacity,loadedRooms.capacity-before);
#else
#ifdef ENG_CAMPAIGN
            walk::dom::data=nullptr;
            walk::dom::mesh=nullptr;
            walk::dom::indices=nullptr;
            walk::dom::keys=nullptr;
            ramsyscall_printf("ENG_CAMPAIGN hall_enter tick=%u\n",replayTick);
#else
            metrics::reusableBytes+=walk::yard::room::bytes;
#endif
#endif
        }
    }
#ifdef ENG_CAMPAIGN
    if(command>=0 && command<walk::obs::ticks && walk::obs::frame==command+1){
        int yaw;
        walk::hashStep(walk::replayState,yaw);
        if(walk::obs::frame==walk::obs::ticks){
            ramsyscall_printf("ENG_REPLAY ticks=%d controls=%u state=%u\n",
                walk::obs::frame,walk::padHash,walk::replayState);
            ramsyscall_printf("ENG_ACTIONS mask=%u hud=%u\n",Engrenagens::verifyActions(),walk::hudHash);
        }
    }
#endif
    if(walk::obs::frame>=0)
        replayTick=handoffTick+clamp(walk::obs::frame,0,walk::obs::ticks);
    info=walk::info;
    pulse=walk::pulse;
}

namespace yard::room {
void begin(psyqo::GPU& gpu){
    if(playingNow)walk::yard::room::begin(gpu);
    else movie::yard::room::begin(gpu);
}
void submit(psyqo::GPU& gpu){
    if(playingNow)walk::yard::room::submit(gpu);
    else movie::yard::room::submit(gpu);
}
}
void render(){
    if(playingNow){
        walk::render();
#ifndef ENG_STEPS_VERIFY
        stepsAudio::gameFrame();
#endif
    }else{
        // At low frame rates a predicted double-buffer flip can precede
        // the corresponding audio by most of a field pair. Keep the
        // subtitle and the voice tied to the same submitted buffer.
#ifdef ENG_STEPS_VERIFY
        // Fixed-image verification has no wall-clock audio. Use normal
        // cadence separately to verify playback, dialogue and the handoff.
        movie::render();
#else
        int target=stepsAudio::captionTick();
        if(rate10>0 && rate10<180 && target>0)--target;
        movie::render(target);
        stepsAudio::submitted();
#endif
    }
#ifdef ENG_DEV32
    // The runner reads this word on the guest CPU bus after each field.
    if(!walk::yard::room::touring()){
        unsigned visible=replayTick;
        if(playingNow && walk::obs::frame>walk::obs::ticks)++visible;
        *reinterpret_cast<volatile uint32_t*>(0x81fffffcu)=visible;
    }
#endif
}
}

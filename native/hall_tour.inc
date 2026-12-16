// Standalone cell block camera. No campaign timeline, actor data or speech.
namespace playing {
#include "marcus.inc"
}
namespace marcus {
namespace walk=playing::marcus;
namespace yard=walk::yard;
using walk::info;
using walk::pulse;
#ifdef ENG_HALL_STREAM
#include "hall_stream.inc"
#endif

bool load(psyqo::GPU& gpu,const Ps1EmbeddedAsset& block,unsigned offset){
    using namespace yard::room;
    constexpr unsigned textureBytes=(64*8+192*384)*2;
    constexpr unsigned roomBytes=32+textureBytes+128*sizeof(Patch);
    constexpr unsigned loopBytes=46896, base=0x2000;
    static_assert(sizeof(FramePair)<=32+textureBytes && !(loopBytes&15));
#ifdef ENG_HALL_STREAM
    static_assert(hallCd::totalBytes==roomBytes+loopBytes && hallCd::soundBytes==loopBytes);
    if(!hallCd::load(gpu,block,offset,base))return false;
#else
    check(block.Length==offset+roomBytes+loopBytes);
    auto* room=he_ps1_authored_archive+(block.Data-he_ps1_authored_archive)+offset;
    check(!(reinterpret_cast<uintptr_t>(room)%alignof(FramePair)));
    check(room[16]==7 && !room[17] && !room[18]);
    yard::room::load(gpu,room);

    // Both uploads completed. Overlay their staging bytes with the two DMA
    // lists and projection grid. The descriptors after the pixels stay live.
    packets=new(room) FramePair;
    const auto* sound=room+roomBytes;
    check(sound[1]==4 && sound[loopBytes-15]==3);
    psyqo::SPU::dmaWrite(base,sound,loopBytes);
#endif
    metrics::sceneVram=textureBytes;
    psyqo::SPU::ChannelPlaybackConfig cfg{};
    cfg.volumeLeft=cfg.volumeRight=0x2400;
    cfg.sampleRate.value=1024;
    cfg.adsr=0x000f;
    psyqo::SPU::playADPCM(11,base,cfg,true);
    metrics::spuBytes=base+loopBytes;
    ramsyscall_printf("ENG_HALL direct=1 room=%u packets=%u audio=%u spu=%u cpu=%u\n",
                      roomBytes,unsigned(sizeof(packets->slots)),loopBytes,metrics::spuBytes,metrics::cpuOnlyBytes);
    return true;
}

void tick(int buttons,const Sample&){
    buttons&=~Siege::Triangle;
    const int edge=buttons&~walk::previousButtons;
    walk::previousButtons=buttons;
    walk::tickTour(edge);
}
void render(){walk::renderTour();}
}

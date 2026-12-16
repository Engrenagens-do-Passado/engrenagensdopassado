// The GPU scene and its voices have the same lifetime. The game keeps the
// room loop, the entry cue and the foot contacts in sound RAM across the cut.
namespace stepsAudio {
constexpr unsigned bytes=1280*1024, base=0xc000, limit=0x70000, ring=32768;
struct Bank {
    uint32_t magic,size,choice,stream;
    uint32_t offset[17]; // room, four contacts, entry, eleven lines
    uint32_t route[5];   // question followed by both pairs of replies
};
static_assert(sizeof(Bank)==104);
Bank bank;
const uint8_t* source;
Ps1HvidAudio bed;
unsigned queued=0,loaded=0,spoken=0,contacts=0;
int elapsed=0;
bool draining=false;
unsigned presented[2]{},startField=0,lastField=0,previousFields=0;
unsigned footCount[2]{},playedFeet=0;
int displayTick=-1;

void fill(){
    // The encoder resets prediction every 256 bytes for independent Queue calls.
    const unsigned left=bank.stream-queued;
    const unsigned free=bed.FreeBytes()&~255u;
    const unsigned count=left<free?left:free;
    if(!count)return;
    check(bed.Queue(source+bank.choice+queued,count));
    queued+=count;
    if(queued==bank.stream)bed.Finish();
}

void load(const uint8_t* data){
    bank=*reinterpret_cast<const Bank*>(data);
    check(bank.magic==0x32555053 && bank.size && bank.size<=limit-base &&
          bank.choice && bank.choice<=bank.size && bank.stream &&
          bank.stream<=bytes-sizeof(Bank)-bank.size-bank.choice &&
          !((bank.size|bank.choice|bank.stream)&15));
    for(unsigned i=0;i<17;++i)
        check(!(bank.offset[i]&15) && bank.offset[i]<bank.size &&
              (!i || bank.offset[i]>bank.offset[i-1]));
    check(bank.route[0]==bank.offset[6] && bank.route[1]<=bank.offset[12] &&
          bank.choice<=bank.offset[14]-bank.offset[6]);
    for(unsigned i=1;i<5;++i)
        check(!(bank.route[i]&15) && bank.route[i]>bank.route[i-1] &&
              bank.route[i]<bank.route[0]+bank.choice);
    psyqo::SPU::dmaWrite(base,data+sizeof(Bank),bank.size);
    source=data+sizeof(Bank)+bank.size;
    check(bed.Open());
    bed.SetVolume(0x2700);
    fill();
    ramsyscall_printf("ENG_AUDIO ready=1 ram=%u bank=%u ring=%u spu_peak=%u\n",
                      bytes,bank.size,ring,base+bank.size+ring);
}

void play(unsigned channel,unsigned offset,unsigned volume,unsigned pitch=2048){
    psyqo::SPU::ChannelPlaybackConfig cfg{};
    cfg.volumeLeft=cfg.volumeRight=volume;
    cfg.sampleRate.value=pitch;
    cfg.adsr=0x000f;
    psyqo::SPU::playADPCM(channel,base+offset,cfg,true);
}

// PSYQo sends the ordering table at the next flip, then displays it one
// flip later. At stock clock those two frames can span many VBlanks. Key
// each voice when its caption buffer is displayed, even on catch-up frames.
int captionTick(){
    const unsigned now=movie::device->getFrameCount();
    const unsigned fields=now-lastField;
    lastField=now;
    const unsigned latency=fields+previousFields;
    previousFields=fields;
    const unsigned visible=presented[movie::device->getParity()&1];
    if(!startField && (visible&0x80000000u)){
        startField=now;
        play(11,bank.offset[0],0x2400,1024);
        check(bed.Play());
    }
    if(spoken<movie::captionCount && (visible&(1u<<spoken))){
        play(12+(spoken&1),bank.offset[6+spoken],0x3100);
        ramsyscall_printf("ENG_AUDIO line=%u tick=%d samples=%u\n",spoken,movie::captions[spoken].first,bed.PlayedSamples());
        ++spoken;
    }
    if(!startField)return movie::cursor;
    // Use the last full double-buffer cycle rather than extrapolating a
    // single long frame. Round to the nearest expected presentation.
    const int predicted=int(now-startField+latency+latency/4)/2;
    if(displayTick<predicted)displayTick=predicted;
    return displayTick;
}

void submitted(){
    presented[movie::device->getParity()&1]=movie::cursor<0?0:0x80000000u|movie::seenCaptions;
}

void movieTick(int tick){
    if(tick<0)return;
    fill();
    // Reuse the first six lines for the question, then two more for
    // replies. No transfer or SPU reset is needed on the handoff frame.
    const unsigned retired=tick>=1515?bank.choice:tick>=1330?bank.route[1]-bank.route[0]:0;
    if(loaded<retired){
        unsigned count=retired-loaded;
        if(count>1024)count=1024;
        psyqo::SPU::dmaWrite(base+bank.offset[6]+loaded,source+loaded,count);
        loaded+=count;
    }
}

void handoff(){
    check(loaded==bank.choice && queued==bank.stream && spoken==movie::captionCount);
    source=nullptr;
    draining=true;
    play(14,bank.offset[5],0x2300,1024);
    presented[0]=presented[1]=0;
    // The remaining tail belongs to the IRQ-driven ring. Both adjacent
    // launch slots are reusable now, even while that voice is still playing.
    movie::pool.base-=bytes;
    movie::pool.capacity+=bytes;
    metrics::reusableBytes=movie::pool.capacity;
    ramsyscall_printf("ENG_AUDIO handoff lines=%u queued=%u tail=%u available=%u\n",
                      spoken,queued,bed.BufferedBytes(),metrics::reusableBytes);
}

void gameTick(int oldPhase){
    if(draining && !bed.BufferedBytes()){
        ramsyscall_printf("ENG_AUDIO drained samples=%u underruns=%u spu_live=%u\n",
                          bed.PlayedSamples(),bed.Underruns(),base+bank.offset[6]+bank.choice);
        bed.Close();
        draining=false;
    }
    const auto& m=walk::motion;
    if(m.Speed && oldPhase/(20*256)!=m.Phase/(20*256)){
        if(!contacts)ramsyscall_printf("ENG_AUDIO first_step tick=%d\n",handoffTick+elapsed);
        ++contacts;
    }
    ++elapsed;
    if(walk::obs::frame==walk::obs::ticks)
        ramsyscall_printf("ENG_AUDIO end contacts=%u\n",contacts);
}

void gameFrame(){
    const unsigned parity=movie::device->getParity()&1;
    while(playedFeet<footCount[parity]){
        play(15+(playedFeet&1),bank.offset[1+(playedFeet%4)],0x3500);
        ++playedFeet;
    }
    footCount[parity]=contacts;
    // path::seen is cumulative. Consume the first question panel and the
    // replies actually displayed, including a late arrival in interactive play.
    static unsigned heard=0;
    const unsigned next=presented[parity]&~heard;
    heard|=next;
    for(unsigned i=0;i<5;++i){
        if(!(next&(i?8u<<i:1u)))continue;
        play(12+(i&1),bank.route[i],0x2d00,i?1024:2048);
        ramsyscall_printf("ENG_AUDIO route=%u tick=%d\n",i,handoffTick+elapsed-1);
    }
    presented[parity]=walk::path::seen;
}
}

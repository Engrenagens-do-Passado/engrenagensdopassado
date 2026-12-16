// Room tone and foot contacts stay resident. Each one-shot owns its SPU
// range until that channel consumes the final non-looping ADPCM block.
namespace stepsAudio {
constexpr unsigned bytes=1600*1024, base=0xc000, limit=0x70000, ring=32768;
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
constexpr unsigned introCount=movie::captionCount, question=introCount, entry=question+5;
constexpr unsigned chunk=1024;
unsigned resident[entry+1]{},spuLive=base;
struct Voice { unsigned id,field; bool active; };
Voice voices[3]{}; // channels 12, 13 and the entry effect on 14
bool selected=false;
movie::ScenePool staging{};

void release(unsigned id,bool skipped=false){
    const unsigned size=resident[id];
    check(size && spuLive>=base+bank.offset[5]+size);
    resident[id]=0;
    spuLive-=size;
    ramsyscall_printf("ENG_AUDIO free=%u bytes=%u skipped=%u tick=%d spu_live=%u\n",
                      id,size,unsigned(skipped),draining||!source?handoffTick+elapsed:movie::cursor,spuLive);
}

void collect(){
    // ENDX is latched until the next key-on. Never read the previous clip's
    // bit during the field that starts its replacement, even on catch-up ticks.
    const unsigned ended=*reinterpret_cast<volatile uint16_t*>(0x1f801d9c);
    const unsigned field=movie::device->getFrameCount();
    for(unsigned i=0;i<3;++i){
        auto& v=voices[i];
        if(v.active && field!=v.field && (ended&(1u<<(12+i)))){
            v.active=false;
            release(v.id);
        }
    }
}

void reclaimRam(){
    // The initial DMA is synchronous. Its RAM source can be used immediately,
    // followed by each copied reply and the parts already queued to HVID.
    staging.capacity=sizeof(Bank)+bank.size+loaded+(loaded==bank.choice?queued:0);
    metrics::reusableBytes=movie::pool.capacity-movie::pool.used+staging.capacity-staging.used;
}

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
    check(bank.route[0]==bank.offset[6] && bank.choice<=bank.size-bank.offset[6]);
    for(unsigned i=1;i<5;++i)
        check(!(bank.route[i]&15) && bank.route[i]>bank.route[i-1] &&
              bank.route[i]<bank.route[0]+bank.choice);
    psyqo::SPU::dmaWrite(base,data+sizeof(Bank),bank.size);
    resident[entry]=bank.offset[6]-bank.offset[5];
    for(unsigned i=0;i<introCount;++i)
        resident[i]=(i+1<introCount?bank.offset[7+i]:bank.size)-bank.offset[6+i];
    spuLive=base+bank.size+ring;
    staging.base=const_cast<uint8_t*>(data);
    source=data+sizeof(Bank)+bank.size;
    check(bed.Open());
    bed.SetVolume(0x2700);
    fill();
    reclaimRam();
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

void oneShot(unsigned id,unsigned channel,unsigned volume,unsigned pitch=2048){
    auto& v=voices[channel-12];
    check(!v.active && resident[id]);
    const unsigned offset=id==entry?bank.offset[5]:
                          id<question?bank.offset[6+id]:bank.route[id-question];
    play(channel,offset,volume,pitch);
    v={id,movie::device->getFrameCount(),true};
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
        play(11,bank.offset[0],0x1200,1024);
        check(bed.Play());
    }
    if(spoken<movie::captionCount && (visible&(1u<<spoken))){
        oneShot(spoken,12+(spoken&1),0x3100);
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
    collect();
    fill();
    // Preload near the end of the movie. Never overwrite a later line that
    // finished out of order or a voice still playing at the stock CPU clock.
    const int start=handoffTick-int((bank.choice+chunk-1)/chunk)-8;
    if(tick>=start && loaded<bank.choice){
        unsigned available=bank.choice;
        for(unsigned i=0;i<introCount;++i)if(resident[i]){
            const unsigned first=bank.offset[6+i]-bank.route[0];
            if(first<available)available=first;
            break;
        }
        if(loaded<available){
            const unsigned count=available-loaded>chunk?chunk:available-loaded;
            psyqo::SPU::dmaWrite(base+bank.route[0]+loaded,source+loaded,count);
            loaded+=count;
            spuLive+=count;
            if(loaded==bank.choice)for(unsigned i=0;i<5;++i)
                resident[question+i]=(i<4?bank.route[i+1]:bank.route[0]+bank.choice)-bank.route[i];
        }
    }
    reclaimRam();
}

void handoff(){
    check(loaded==bank.choice && queued<bank.stream && spoken==movie::captionCount);
    draining=true;
    oneShot(entry,14,0x2300,1024);
    presented[0]=presented[1]=0;
    // The movie is free. Keep only unqueued music between the two pools.
    check(!staging.used && staging.base+bytes==movie::pool.base);
    reclaimRam();
    ramsyscall_printf("ENG_AUDIO handoff lines=%u queued=%u tail=%u available=%u music_left=%u\n",
                      spoken,queued,bed.BufferedBytes(),metrics::reusableBytes,bank.stream-queued);
}

void gameTick(int oldPhase){
    collect();
    if(!selected && walk::path::route!=walk::path::None){
        selected=true;
        const unsigned unused=question+(walk::path::route==walk::path::Combat?3:1);
        release(unused,true);
        release(unused+1,true);
    }
    if(draining && source){
        const unsigned before=staging.capacity;
        fill();
        staging.capacity=sizeof(Bank)+bank.size+bank.choice+queued;
        if(queued==bank.stream){
            // The final packets now live entirely in the SPU ring. Preserve
            // memory returned by the room transition between music refills.
            check(!movie::pool.used && !staging.used);
            source=nullptr;
            movie::pool.base=staging.base;
            movie::pool.capacity+=bytes;
            staging={};
            metrics::reusableBytes+=bytes-before;
        }else metrics::reusableBytes+=staging.capacity-before;
    }
    if(draining && !source && !bed.BufferedBytes()){
        spuLive-=ring;
        ramsyscall_printf("ENG_AUDIO drained samples=%u underruns=%u spu_live=%u\n",
                          bed.PlayedSamples(),bed.Underruns(),spuLive);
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
        ramsyscall_printf("ENG_AUDIO end contacts=%u spu_live=%u permanent=%u\n",
                          contacts,spuLive,base+bank.offset[5]);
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
        oneShot(question+i,12+(i&1),0x2d00,i?1024:2048);
        ramsyscall_printf("ENG_AUDIO route=%u tick=%d\n",i,handoffTick+elapsed-1);
    }
    presented[parity]=walk::path::seen;
}
}

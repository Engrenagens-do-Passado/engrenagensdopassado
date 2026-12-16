// Room tone and foot contacts stay resident. Each one-shot owns its SPU
// range until that channel consumes the final non-looping ADPCM block.
namespace stepsAudio {
constexpr unsigned bytes=1584*1024, base=0xc000, limit=0x70000, ring=32768;
#if defined(ENG_CAMPAIGN) && !defined(ENG_RETAIL_CAMPAIGN)
constexpr uint32_t magic=0x34555053; // SPU4, bank, bed, replies
#else
constexpr uint32_t magic=0x33555053; // SPU3
#endif
struct Bank {
    uint32_t magic,size,choice,stream;
    uint32_t offset[17]; // room, four contacts, choice prompt, eleven lines
    uint32_t route[5];   // question followed by both pairs of replies
};
static_assert(sizeof(Bank)==104);
Bank bank;
const uint8_t *source;
#ifdef ENG_RETAIL_CAMPAIGN
constexpr unsigned scoreBytes=64*1024;
unsigned received=0,scoreCapacity=scoreBytes;
#else
const uint8_t *replies;
#endif
Ps1HvidAudio bed;
unsigned queued=0,loaded=0,spoken=0,contacts=0;
int elapsed=0;
bool draining=false;
unsigned presented[2]{},startField=0,lastField=0,previousFields=0;
unsigned footCount[2]{},playedFeet=0;
int displayTick=-1;
constexpr unsigned introCount=movie::captionCount, question=introCount, split=question+5;
constexpr unsigned chunk=1024;
unsigned resident[split+1]{},spuLive=base;
struct Voice { unsigned id,field; bool active; };
Voice voices[3]{}; // channels 12, 13 and the choice prompt on 14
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
#ifdef ENG_RETAIL_CAMPAIGN
    // The CD ring, transfer windows and reused scene ranges are accounted
    // together by campaign::memory, once per displayed frame.
    return;
#else
    // The initial DMA is synchronous. Its RAM source can be used immediately,
    // followed by each copied reply and the parts already queued to HVID.
#ifdef ENG_CAMPAIGN
    staging.capacity=sizeof(Bank)+bank.size+queued;
#else
    staging.capacity=sizeof(Bank)+bank.size+loaded+(loaded==bank.choice?queued:0);
#endif
    metrics::reusableBytes=movie::pool.capacity-movie::pool.used+staging.capacity-staging.used;
#ifdef ENG_STEPS_STREAM
    // During the opening some retired storage now belongs to the next scene.
    check(reservedSceneBytes<=movie::pool.capacity-movie::pool.used);
    metrics::reusableBytes-=reservedSceneBytes;
#endif
#ifdef ENG_PACKED_PLAYER
    // While replies are being copied, the consumed music is a separate span.
    // It joins the staging prefix when the final reply reaches SPU RAM.
#ifdef ENG_STEPS_VERIFY
    // The scanout-only replay never starts the score. Its preloadPlayer
    // call already grants the complete unused score as temporary space.
    const unsigned consumed=bank.stream;
#else
    const unsigned consumed=queued;
#endif
    check(walk::preload::held<=consumed);
    if(loaded<bank.choice)metrics::reusableBytes+=consumed;
    metrics::reusableBytes-=walk::preload::held;
#endif
#ifdef ENG_RECYCLE_PACKETS
    metrics::reusableBytes+=reclaimedGameplay();
#endif
#endif
}

void fill(){
    // The encoder resets prediction every 256 bytes for independent Queue calls.
#ifdef ENG_RETAIL_CAMPAIGN
    const unsigned offset=queued%scoreCapacity;
    unsigned left=received-queued;
    if(received!=bank.stream)left&=~255u;
    if(left>scoreCapacity-offset)left=scoreCapacity-offset;
#else
    const unsigned offset=queued;
    const unsigned left=bank.stream-queued;
#endif
    const unsigned free=bed.FreeBytes()&~255u;
    const unsigned count=left<free?left:free;
    if(!count)return;
    check(bed.Queue(source+offset,count));
    queued+=count;
    if(queued==bank.stream)bed.Finish();
}

#ifdef ENG_RETAIL_CAMPAIGN
void load(const uint8_t* data,uint8_t* score,unsigned bankBytes){
#else
void load(const uint8_t* data){
#endif
    bank=*reinterpret_cast<const Bank*>(data);
    check(bank.magic==magic && bank.size && bank.size<=limit-base &&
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
#ifdef ENG_RETAIL_CAMPAIGN
    check(bank.size+sizeof(Bank)==bankBytes && bank.stream>=scoreBytes);
#endif
    psyqo::SPU::dmaWrite(base,data+sizeof(Bank),bank.size);
    resident[split]=bank.offset[6]-bank.offset[5];
    for(unsigned i=0;i<introCount;++i)
        resident[i]=(i+1<introCount?bank.offset[7+i]:bank.size)-bank.offset[6+i];
    spuLive=base+bank.size+ring;
#ifdef ENG_RETAIL_CAMPAIGN
    __builtin_memcpy(score,data+bankBytes,scoreBytes);
    source=score;
    received=scoreBytes;
#else
    staging.base=const_cast<uint8_t*>(data);
#ifdef ENG_CAMPAIGN
    source=data+sizeof(Bank)+bank.size;
    replies=source+bank.stream;
#else
    replies=data+sizeof(Bank)+bank.size;
    source=replies+bank.choice;
#endif
#endif
    check(bed.Open());
    bed.SetVolume(0x2700);
    fill();
    reclaimRam();
    ramsyscall_printf("ENG_AUDIO ready=1 ram=%u bank=%u ring=%u spu_peak=%u\n",
#ifdef ENG_RETAIL_CAMPAIGN
                      scoreBytes,bank.size,ring,base+bank.size+ring);
#else
                      bytes,bank.size,ring,base+bank.size+ring);
#endif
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
    const unsigned offset=id==split?bank.offset[5]:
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
    // Round toward the nearest display frame. With long render times the
    // next possible flip can be over 100 ms away. Reserve an extra eighth
    // of the double-buffer cycle and round the allowance to whole fields.
    const unsigned allowance=latency>6?(3*latency+4)/8:latency/4;
    const int predicted=int(now-startField+latency+allowance)/2;
    if(displayTick<predicted)displayTick=predicted;
    return displayTick;
}

void submitted(){
    presented[movie::device->getParity()&1]=movie::cursor<0?0:0x80000000u|movie::seenCaptions;
}

#ifdef ENG_RETAIL_CAMPAIGN
// Replies reuse the SPU lines in chronological order, respecting ENDX. A
// late voice restricts the next DMA even if later speakers have stopped.
unsigned replySpace(){
    unsigned end=bank.choice;
    for(unsigned i=0;i<introCount;++i)if(resident[i]){
        const unsigned start=bank.offset[6+i]-bank.route[0];
        if(start<end)end=start;
        break;
    }
    return end-loaded;
}
void putReply(const uint8_t* data,unsigned count){
    check(count && !(count&15) && count<=replySpace());
    psyqo::SPU::dmaWrite(base+bank.route[0]+loaded,data,count);
    loaded+=count;
    spuLive+=count;
    if(loaded==bank.choice)for(unsigned i=0;i<5;++i)
        resident[question+i]=(i<4?bank.route[i+1]:bank.route[0]+bank.choice)-bank.route[i];
}
#elif defined(ENG_PACKED_PLAYER)
void preloadPlayer(int tick,unsigned safeBytes){
    check(safeBytes<=bank.stream);
    walk::preload::advance(tick,const_cast<uint8_t*>(source),safeBytes);
}
#endif

void movieTick(int tick){
    if(tick<0)return;
    collect();
    fill();
#ifndef ENG_RETAIL_CAMPAIGN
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
            psyqo::SPU::dmaWrite(base+bank.route[0]+loaded,replies+loaded,count);
            loaded+=count;
            spuLive+=count;
            if(loaded==bank.choice)for(unsigned i=0;i<5;++i)
                resident[question+i]=(i<4?bank.route[i+1]:bank.route[0]+bank.choice)-bank.route[i];
        }
    }
#ifdef ENG_PACKED_PLAYER
    preloadPlayer(tick,queued);
#endif
#endif
    reclaimRam();
}

void handoff(){
    check(loaded==bank.choice && queued<bank.stream && spoken==movie::captionCount);
    draining=true;
    presented[0]=presented[1]=0;
    // The movie is free. Keep only unqueued music between the two pools.
#ifndef ENG_RETAIL_CAMPAIGN
    check(staging.base+bytes==movie::pool.base);
#endif
#if defined(ENG_PACKED_PLAYER) && defined(ENG_RECYCLE_PACKETS)
    check(staging.used==sizeof(walk::yard::room::FramePair) && !walk::preload::held);
#else
    check(!staging.used);
#endif
    reclaimRam();
    ramsyscall_printf("ENG_AUDIO handoff lines=%u queued=%u tail=%u available=%u music_left=%u\n",
                      spoken,queued,bed.BufferedBytes(),metrics::reusableBytes,bank.stream-queued);
}

void gameTick(int oldPhase){
    collect();
    // The sound leads the choice panel by seven ticks in the PC recording.
    // Use the local dialogue clock so waiting in the cell delays both.
    if(walk::path::timeline.ChoiceSound() && resident[split] && !voices[2].active){
        oneShot(split,14,0x2000,1024);
        ramsyscall_printf("ENG_AUDIO split tick=%d\n",handoffTick+elapsed);
    }
    if(!selected && walk::path::route!=walk::path::None){
        selected=true;
        const unsigned unused=question+(walk::path::route==walk::path::Combat?3:1);
        release(unused,true);
        release(unused+1,true);
    }
    if(draining && source){
#ifdef ENG_CAMPAIGN
        // The former bank and streamed prefix now contain the playable scene.
        // Do not return them a second time when the final music packet drains.
        fill();
        if(queued==bank.stream){
            source=nullptr;
#ifndef ENG_RETAIL_CAMPAIGN
            replies=nullptr;
            staging={};
#endif
        }
#else
        const unsigned before=staging.capacity;
        fill();
        staging.capacity=sizeof(Bank)+bank.size+bank.choice+queued;
        if(queued==bank.stream){
            // The final packets now live entirely in the SPU ring. Preserve
            // memory returned by the room transition between music refills.
            check(!movie::pool.used && staging.used<=before);
            source=nullptr;
            // The room's two live lists can still own the start of this bank.
            movie::pool.base=staging.base+staging.used;
            movie::pool.capacity+=bytes-staging.used;
            staging={};
            metrics::reusableBytes+=bytes-before;
        }else metrics::reusableBytes+=staging.capacity-before;
#endif
    }
    if(draining && !source && !bed.BufferedBytes()){
        spuLive-=ring;
        ramsyscall_printf("ENG_AUDIO drained samples=%u underruns=%u spu_live=%u\n",
                          bed.PlayedSamples(),bed.Underruns(),spuLive);
        bed.Close();
        draining=false;
    }
    const auto& m=walk::motion;
    if(Engrenagens::CampaignTimeline::Footstep(m.Speed,oldPhase,m.Phase)){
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
    // The room submits its caption before this callback. Consume the previous
    // rendered panel, one flip ahead of the cinematic double-buffer schedule.
    static unsigned heard=0;
    const unsigned next=presented[parity^1]&~heard;
    heard|=next;
    for(unsigned i=0;i<5;++i){
        if(!(next&(i?8u<<i:1u)))continue;
        oneShot(question+i,12+(i&1),0x2d00,i?1024:2048);
        ramsyscall_printf("ENG_AUDIO route=%u tick=%d\n",i,handoffTick+elapsed-1);
    }
    presented[parity]=walk::path::seen;
}
}

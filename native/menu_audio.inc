namespace cues {
// Match DefaultWarSkin.SoundCues. Each resident effect uses two voices.
enum Cue { Clicked, Closed, Up, Down, Decrement, Increment, Count };
Ps1SpuStereoBank<Count> bank;
unsigned nextVoice=16;

void load(const uint8_t* source,unsigned bytes){
    check(bank.Load(metrics::spuBytes,source,bytes));
    metrics::spuBytes+=bank.ResidentBytes();
    ramsyscall_printf("ENG_MENU_SFX stereo=1 rate=44100 clips=%u bytes=%u\n",
                      unsigned(Count),bank.ResidentBytes());
}

void play(Cue cue){
    if(!settings.clicks || !soundLevel)return;
    // Rotate three pairs so navigation can overlap the previous cue's tail.
    check(bank.Play(cue,nextVoice,unsigned(soundLevel)*0x400));
    nextVoice=nextVoice==20?16:nextVoice+2;
}
}

// Helengine owns the SPU ring and voice 23. The menu owns the position in
// its session data and decides when to suspend the score for gameplay.
namespace music {
Ps1HvidAudio stream;
const uint8_t* data;
unsigned length, available, cursor, underruns;

void report(const char* state){
    ramsyscall_printf("ENG_MENU_MUSIC %s samples=%u buffered=%u underruns=%u\n",
                      state,stream.PlayedSamples(),stream.BufferedBytes(),stream.Underruns());
}

void fill(){
    // Each 256-byte packet resets prediction. Queue the last few whole
    // blocks as a short packet, then immediately wrap to the first packet.
    unsigned free=stream.FreeBytes()&~255u;
    while(free && cursor<available){
        unsigned count=length-cursor;
        if(count>free)count=free;
        if(count>available-cursor)count=(available-cursor)&~255u;
        if(!count)break;
        check(stream.Queue(data+cursor,count));
        cursor+=count;
        if(cursor==length){
            cursor=0;
            report("loop_queued");
        }
        free=(free-count)&~255u;
    }
}

void volume(int level){
    stream.SetVolume(unsigned(level)*0x500);
}

void start(const uint8_t* source,unsigned bytes,int level){
    check(bytes>=Ps1HvidAudio::RingBytes && !(bytes&15));
    data=source;
    available=length=bytes;
    cursor=underruns=0;
    check(stream.Open());
    metrics::spuBytes+=Ps1HvidAudio::RingBytes;
    volume(level);
    fill();
    check(stream.Play());
    report("start");
}

void tick(){
    fill();
    if(stream.Underruns()!=underruns){
        underruns=stream.Underruns();
        check(stream.Play());
        report("restart");
    }
}

void pause(){
    stream.Pause();
    report("pause");
}

void resume(){
    fill();
    check(stream.Play());
    report("resume");
}
}

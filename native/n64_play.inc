#include "n64_frame.inc"
#include "n64_pad.inc"
#include "n64_materials.inc"
#include "n64_hud.inc"

void dashboard(){
    Nintendo64Ui::Begin();
    blit(labels[0],320,16,0,0);
    if(front::settings.fps)panel();
}

struct PlayAudio {
    int contacts=0,voices=0,prompts=0;
    bool load(SoundBank& sound){
        constexpr const char* clips[]={
            "rom:/play0.wav64","rom:/play1.wav64","rom:/play2.wav64","rom:/play3.wav64",
            "rom:/play4.wav64","rom:/play5.wav64","rom:/play6.wav64","rom:/play7.wav64",
            "rom:/play8.wav64","rom:/play9.wav64","rom:/play10.wav64","rom:/play11.wav64"};
        for(int i=0;i<12;++i)if(!sound.Load(i,clips[i],i==1))return false;
        return true;
    }
    bool tick(SoundBank& sound,int phase){
        auto& timeline=r::path::timeline;
        const float gain=front::settings.effects*.1f;
        if(timeline.Footstep(r::motion.Speed,phase,r::motion.Phase)){
            if(!sound.Play(2+(contacts&3),gain*.65f))return false;
            ++contacts;
        }
        if(timeline.ChoiceSound()){
            if(!sound.Play(6,gain*.65f))return false;
            ++prompts;
        }
        int line=timeline.VoiceCue();
        if(line>=0){
            if(line>4 || !sound.Play(7+line,gain))return false;
            voices|=1<<line;
            debugf("ENG_PLAY_VOICE tick=%d line=%d\n",r::executed,line);
        }
        return true;
    }
};

void observeInterest(const r::obs::Input& input,int tick,int before){
    bool held=(input.keys&Engrenagens::CampaignInput::Inspect)!=0;
    int weight=r::motion.LookWeight;
    if(weight!=before && (!weight || weight==256 || !before || before==256))
        debugf("ENG_LOOK tick=%d held=%d weight=%d\n",tick,int(held),weight);
}

bool play(SoundBank& sound,const Nintendo64Controllers& pads){
    if(dfs_close(poses)!=DFS_ESUCCESS || !sound.Unload(0))return false;
    // Opening, menu and gameplay use disjoint lifetimes in the same arena.
    if(!Nintendo64RomData::Load("play.bin",playData))return false;
    const bool replay=std::memcmp(playData,"RPL3",4)==0;
    PlayAudio audio;
    if(!r::load(playData,!replay) || !materials::load() || !audio.load(sound))return false;
    if(!playHud::load())return false;
    r::menu.speed=front::settings.speed;
    r::menu.invert=front::settings.invert;
    r::menu.swap=front::settings.swap;
    for(int i=0;i<3072;i++)indices[i]=i+i/63;
    TexturedFrame frame{};
    frame.mixer=&sound;
    frame.diagnostics=dashboard;
    r::Controller controller;
    pads.Poll();
    joypad_inputs_t physical{};
    pads.Read(JOYPAD_PORT_1,physical);
    controller.previous=n64Pad(physical).buttons;
    const int handoff=playbackTicks();
    if(!front::flow.GameplayReady())return false;
    // Only the reference run contains the PC loading interval (4861..4985).
    const uint64_t lead=replay?62ull*1000000/CampaignOpening::Rate:0;
    if(replay){
        if(!video.BeginFrame())return false;
        video.Clear();
        dashboard();
        if(!video.EndFrame())return false;
    }
    sound.BeginTimeline();
    if(!sound.Play(0,front::settings.music*.085f))return false;
    do {sound.Update();} while(sound.PlaybackUs()<=lead);
    if(!front::flow.GiveControl(handoff,handoff) || !sound.Play(1,front::settings.effects*.03f))return false;
    debugf("ENG_FLOW opening=%d stage=%d\n",handoff,int(front::flow.stage));
    video.SetClearColor(18,24,30);
    stats.Begin();
    panelValues(0);
    const auto epoch=get_ticks_us();
#ifdef ENG_N64_FULL_CAMPAIGN
    constexpr int stopTick=r::count;
#else
    // The historical ceiling checkpoint includes a second of restored control.
    constexpr int stopTick=1260;
#endif
    int tick=0,last=-1,lastX=0,lastY=0,nextShot=0;
    for(;;){
        sound.Update();
        auto elapsed=sound.PlaybackUs()-lead;
        int now=int(elapsed*CampaignOpening::Rate/1000000);
        if(tick>now)continue;
        if(replay && tick==stopTick){
            debugf("ENG_PLAY_SHOT tick=%d\n",tick);
            debugf("ENG_PLAY_AUDIO contacts=%d voices=%d prompts=%d\n",audio.contacts,audio.voices,audio.prompts);
            debugf("ENG_PLAY_AV elapsed_us=%u played_us=%u\n",unsigned(get_ticks_us()-epoch),unsigned(elapsed));
            r::actionChecks=Engrenagens::verifyActions();
            bool ok=r::executed==stopTick && !r::motion.LookWeight && r::path::route==r::path::Combat;
            debugf("ENG_ACTIONS mask=%u hud=%u\n",r::actionChecks,r::hudHash);
            debugf("ENG_PROBE end ticks=%d controls=%u state=%u frames=%d seen=%u tris=%u ok=%d\n",
                   r::executed,r::controls,r::states,r::rendered,r::visible,frame.total,int(ok));
            while(true)sound.Update();
        }
        if(!replay){
            pads.Poll();
            pads.Read(JOYPAD_PORT_1,physical);
        }
        const auto pad=n64Pad(physical);
        const int buttons=pad.sample().keys;
        bool active=false;
        // Absorb single-buffer jitter. If the device really is late, advance all
        // input and audio events once, even for a tick that cannot be presented.
        if(now==tick+1)--now;
        if(replay && now>=stopTick)now=stopTick-1;
        for(;tick<=now;++tick){
            int phase=r::motion.Phase;
            if(replay){
                int before=r::motion.LookWeight;
                const auto& command=r::scene->commands[tick];
                r::advance(command);
                observeInterest(command,tick,before);
            }else if(!controller.tick(pad))continue;
            if(!audio.tick(sound,phase))return false;
            ++r::executed;
            active=true;
        }
        if(!active)continue;
        unsigned before=frame.total;
        auto drawStart=get_ticks_us();
        if(!r::drawScene(frame,r::executed-1))return false;
        if(r::rendered==1)debugf("ENG_GAMEPLAY ready tick=%d stage=%d live=%d\n",
                         handoff,int(front::flow.stage),int(!r::motion.RecordedPassage));
        if(replay && tick-1>=nextShot){
            debugf("ENG_PLAY_SHOT tick=%d\n",tick-1);
            nextShot+=CampaignOpening::Rate;
        }
        if(!replay && (last!=buttons || pad.x!=lastX || pad.y!=lastY)){
            debugf("ENG_PAD keys=%d tick=%d lx=%d ly=%d x=%d z=%d\n",buttons,r::executed,
                   pad.x,pad.y,r::motion.X,r::motion.Z);
            last=buttons;lastX=pad.x;lastY=pad.y;
        }
        if(stats.Presented(drawStart,frame.total-before)){
            panelValues(r::executed-r::rendered);
            debugf("ENG_PLAY_STATS fps10=%u ram_kib=%u tick=%d frames=%d tris=%u draw_us=%u\n",
                   unsigned(stats.FpsTenths),unsigned(stats.UsedKiB),r::executed,r::rendered,
                   unsigned(stats.AverageTriangles),unsigned(stats.AverageDrawUs));
        }
    }
}

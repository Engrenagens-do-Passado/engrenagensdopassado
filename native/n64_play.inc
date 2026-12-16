#include "n64_frame.inc"
#include "n64_pad.inc"

void dashboard(){
    Nintendo64Ui::Begin();
    blit(labels[0],320,16,0,0);
    if(front::settings.fps)panel();
}

bool play(Nintendo64SoundBank<8>& sound,const Nintendo64Controllers& pads){
    if(dfs_close(poses)!=DFS_ESUCCESS || !sound.Unload(0))return false;
    // Opening, menu and gameplay use disjoint lifetimes in the same arena.
    if(!Nintendo64RomData::Load("play.bin",playData) || !r::load(playData,true))return false;
    static uint8_t glyphs[7*128];
    if(!Nintendo64RomData::Load("font.bin",glyphs))return false;
    r::hud::font=glyphs;
    r::menu.speed=front::settings.speed;
    r::menu.invert=front::settings.invert;
    r::menu.swap=front::settings.swap;
    for(int i=0;i<3072;i++)indices[i]=i+i/63;
    video.SetClearColor(18,24,30);
    Frame frame{};
    frame.diagnostics=dashboard;
    r::Controller controller;
    pads.Poll();
    joypad_inputs_t physical{};
    pads.Read(JOYPAD_PORT_1,physical);
    controller.previous=n64Pad(physical).buttons;
    const int handoff=playbackTicks();
    if(!front::flow.GameplayReady() || !front::flow.GiveControl(handoff,handoff))return false;
    stats.Begin();
    panelValues(0);
    const auto epoch=get_ticks_us();
    int tick=0,shown=0,last=-1,lastX=0,lastY=0;
    for(;;){
        sound.Update();
        int now=int((get_ticks_us()-epoch)*CampaignOpening::Rate/1000000);
        if(tick>now)continue;
        pads.Poll();
        pads.Read(JOYPAD_PORT_1,physical);
        const auto pad=n64Pad(physical);
        const int buttons=pad.sample().keys;
        bool active=false;
        for(;tick<=now;++tick){
            if(controller.tick(pad)){++r::executed;active=true;}
        }
        if(!active)continue;
        unsigned before=r::submitted;
        auto drawStart=get_ticks_us();
        if(!r::drawScene(frame,r::executed-1))return false;
        if(!shown)debugf("ENG_GAMEPLAY ready tick=%d stage=%d live=%d\n",
                         handoff,int(front::flow.stage),int(!r::motion.RecordedPassage));
        if(last!=buttons || pad.x!=lastX || pad.y!=lastY){
            debugf("ENG_PAD keys=%d tick=%d lx=%d ly=%d x=%d z=%d\n",buttons,r::executed,
                   pad.x,pad.y,r::motion.X,r::motion.Z);
            last=buttons;lastX=pad.x;lastY=pad.y;
        }
        ++shown;
        if(stats.Presented(drawStart,r::submitted-before)){
            panelValues(r::executed-shown);
            debugf("ENG_PLAY_STATS fps10=%u ram_kib=%u tick=%d frames=%d\n",
                   unsigned(stats.FpsTenths),unsigned(stats.UsedKiB),r::executed,shown);
        }
    }
}

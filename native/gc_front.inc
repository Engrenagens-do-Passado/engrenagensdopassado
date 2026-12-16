// Match the input timestamps of the other ports, including the six-tick transitions.
void mark(int frame){
    ++marker;
    SYS_Report("ENG_CLIP frame=%d\n",frame);
}
void waitUntil(uint64_t epoch,unsigned tick,unsigned rate=30){
    const uint64_t target=uint64_t(tick)*1000000/rate;
    while(ticks_to_microsecs(gettime()-epoch)+7500<target)VIDEO_WaitVSync();
}
bool play(const gc::GameCubeDiscBank& bank,int id,int channel,int gain,bool loop=false){
    return audio.Play(channel,bank.Get(id),bank.Size(id),22050,gain,loop);
}

alignas(32) uint8_t pcm[240*gc::GameCubeHvid::Samples*2];
bool studios(){
    using Hvid=gc::GameCubeHvid;
    if(media.Size(0)!=sizeof(font) || !media.Get(1) || media.Size(1)>sizeof(profile) || !media.Get(4))return false;
    memcpy(font,media.Get(0),sizeof(font));
    memcpy(profile,media.Get(1),media.Size(1));
    r::hud::font=font;
    live=*media.Get(4);
    phase=1;
    if(!ui())return false;
    screen.Present();
    SYS_Report("ENG_READY live=%d\n",int(live));
    if(!live)for(int i=0;i<185;i++)VIDEO_WaitVSync();
    for(int i=0;i<2;i++){
        Hvid film;
        if(!film.Open(media.Get(i+2),media.Size(i+2)))return false;
        unsigned bytes=film.Frames()*2*Hvid::Samples;
        if(bytes>sizeof(pcm) || !film.CopyAudio(pcm,bytes))return false;
        SYS_Report("ENG_HVID file=%s frames=%u\n",i?"MGS.HVD":"EPIC.HVD",film.Frames());
        screen.ResetMeasurements();
        mark(i?-384:-737);
        uint64_t epoch=gettime();
        if(!audio.Play(0,pcm,bytes,Hvid::Rate*Hvid::Samples,215))return false;
        for(unsigned n=0;n<film.Frames();n++){
            if(!ui() || !screen.Bind(film.Picture(n),Hvid::Width*Hvid::Height*2,Hvid::Width,Hvid::Height,true))return false;
            screen.Sprite(0,30,320,180,0xffffffff);
            present();
            waitUntil(epoch,n+1,Hvid::Rate);
        }
        SYS_Report("ENG_MOVIE end=%d presented=%u dropped=0 us=%u audio_ms=%u\n",
                   i,film.Frames(),unsigned(ticks_to_microsecs(gettime()-epoch)),audio.Milliseconds(0));
        audio.Stop();
    }
    media.Close();
    return true;
}

bool art(int id,int x,int y,int w,int h,int u,int v,int sw,int sh,unsigned color=0xffffffff){
    constexpr int widths[]={320,320,256,128,256},heights[]={240,240,256,240,256};
    float tw=widths[id],th=heights[id];
    if(!screen.Bind(media.Get(id),media.Size(id),tw,th))return false;
    screen.Sprite(x,y,w,h,color,u/tw,v/th,(u+sw)/tw,(v+sh)/th);
    return true;
}
bool menuView(){
    using Rules=r::title::Rules;
    auto& m=r::menu;
    bool title=m.page==Rules::Title,loading=m.page==Rules::Loading;
    if(!ui() || !art(title||loading?0:1,0,0,320,240,0,0,320,240,gray(218+16*(m.light-5))))return false;
    if(title || loading){
        if(!art(2,94,83,132,42,0,0,132,42,paper))return false;
        middle(loading?"LOADING":"PRESS START",142,gray(217+int(36*sinf(m.age*.14f))));
        if(title)middle("2006 EPIC GAMES",192);
    }else{
        const auto& page=r::title::screens[m.page];
        bool cards=m.page==Rules::Difficulty;
        int width=cards?116:page.count>=4?208:154,left=(320-width)/2;
        int top=cards?127:111-page.count*7;
        text(page.name,29,31);
        if(!art(2,28,40,150,6,140,28,112,6))return false;
        if(cards && !art(3,92,44,136,79,0,m.selected*80,128,80))return false;
        if(!page.count)middle("EPIC GAMES",110);
        for(int i=0;i<page.count;i++){
            int y=top+i*14;
            bool on=i==m.selected;
            if(!art(2,left,y,width,12,140,on?0:14,112,12,on?0xffffffff:0xd9d9d9dd))return false;
            auto name=page.rows[i].name;
            const int key=m.SettingAt(i);
            text(name,key?left+6:left+width-6-6*strlen(name),y+2,m.Disabled(i)?0x938a80ff:on?0xffffffff:0xcfc6c1ff);
            if(key){
                char value[8];
                snprintf(value,sizeof(value),"%d",m.Value(key));
                text(value,left+width-19,y+2,warm);
            }
        }
        if(page.count)middle(page.rows[m.selected].hint,cards?179:172);
        text("A ACCEPT    B BACK",29,196);
        text("PROFILE 1",235,196);
    }
    if(m.effect==Rules::Omen){
        int zoom=clamp(m.phase<9?m.phase:17-m.phase,0,8);
        if(!art(4,0,28,320,184,zoom*6,128+zoom*4,168-zoom*12,120-zoom*8,0xffb49000u+zoom*24))return false;
    }
    present();
    return true;
}

r::Controller controller;
bool front(){
    using Rules=r::title::Rules;
    auto& m=r::menu;
    if(!media.Load("dvd:/menu.bin","MNU1",3<<20) || !media.Get(12,496))return false;
    phase=2;
    screen.ResetMeasurements();
    auto epoch=gettime();
    mark(300);
    if(live)SYS_Report("ENG_PAD phase=1 actions=0 tick=0\n");
    if(!play(media,5,0,20*m.music,true))return false;
    for(unsigned i=0;m.page!=Rules::Loading || m.age<20;i++){
        const auto page=m.page;
        if(live)controller.choose(readPad());
        else{
            if(i>=496)return false;
            auto command=media.Get(12)[i];
            if(command)SYS_Report("ENG_MENU_CMD tick=%u key=%s\n",i,command==1?"A":"DOWN");
            m.Tick(command==1,false,command==2?1:0,false);
        }
        if(page!=m.page){
            SYS_Report("ENG_MENU page=%d tick=%u\n",m.page,i);
            if(!live){
                if(m.page==Rules::Main)mark(463);
                if(m.page==Rules::Campaign)mark(630);
                if(m.page==Rules::Single)mark(710);
                if(m.page==Rules::Difficulty)mark(830);
                if(m.page==Rules::Loading)mark(1158);
            }
        }
        if(m.cue && m.clicks && !play(media,5+m.cue,1,22*m.effects))return false;
        if(!menuView())return false;
        waitUntil(epoch,i+1);
    }
    SYS_Report("ENG_MENU end difficulty=%d\n",m.difficulty);
    if(live)SYS_Report("ENG_PAD phase=2 actions=0 tick=0\n");
    audio.Stop();
    media.Close();
    return (live || m.difficulty==1) && r::flow.SelectDifficulty(m.difficulty);
}

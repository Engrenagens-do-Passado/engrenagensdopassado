void objective(const Engrenagens::CampaignHud& view){
    using Hud=Engrenagens::CampaignHud;
    const int offset=promptOffset();
    if(view.objective!=Hud::Hidden){
        int width=view.objective==Hud::Opened?98:view.objective==Hud::Inspect?182:208;
        rect(160-width/2,54+offset,width,view.notice!=Hud::Hidden?34:17,0x101313,4);
        text(view.objective);
        if(view.notice!=Hud::Hidden)text(view.notice);
    }
    if(view.action!=Hud::Hidden){
        rect(73,188,174,17,0x101313,4);
        text(view.action);
    }
}

void draw(){
    if(pulse)return;
    const auto view=Engrenagens::resolveHud(motion,timeline);
    if(done){objective(view);return;}
    if(!elapsed)return;
    auto box=[](int x,int y,int w,int h,int color,int layer){
        rect(x,y+promptOffset(),w,h,color,layer);
    };
    if(age<0){
        if(view.objective>=0){
            box(89,54,142,17,0x101313,4);
            text(view.objective,view.light);
        }
        return;
    }
    if(view.choice){
        box(50,58,220,15,0x101314,4);
        box(50,75,109,34,0x0c1011,4);
        box(161,75,109,34,0x0c1011,4);
        box(50,73,220,1,0x74736b,3);
        text(1,106);text(2);text(3);
        for(int side=0;side<2;++side){
            int x=side?209:111;
            box(x-12,91,24,15,0x45494a,3);
            box(x-11,92,22,13,0x222627,2);
            text(4+side);
            int sign=side?1:-1,tip=side?261:58;
            box(tip-(side?7:0),83,8,2,ivory,2);
            box(tip-(side?1:0),84,2,7,ivory,2);
            for(int n=1;n<=8;++n)box(tip-sign*n,83+n,3,3,ivory,2);
            box(tip-sign*8,92,3,5,ivory,2);
        }
    }else if(view.caption>=0)text(view.caption);
}

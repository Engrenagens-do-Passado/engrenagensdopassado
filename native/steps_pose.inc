int component(const int16_t* axis,Vec v,int base){
    return base+((axis[0]*v.x+axis[1]*v.y+axis[2]*v.z)>>12);
}
Vec pose(const Pose& m,Vec v){
    return {int16_t(component(m.r,v,m.t.x)),int16_t(component(m.r+3,v,m.t.y)),
            int16_t(component(m.r+6,v,m.t.z))};
}
Vec skinPoint(const Pose* joints,const Skin& v){
    Vec p=pose(joints[v.first],v.a);
    if(!v.mix)return p;
    Vec q=pose(joints[v.second],v.b);
    return {int16_t(blend(p.x,q.x,v.mix)),int16_t(blend(p.y,q.y,v.mix)),int16_t(blend(p.z,q.z,v.mix))};
}

[[maybe_unused]] int sine(int n){return blend(sn(n>>2),sn((n>>2)+1),(n&3)*64);}
// Linear crossfade in model space, once per joint before vertex skinning.
// A diagonal combines the two adjacent cycles at the same fractional frame.
#ifdef ENG_PACKED_PLAYER
Pose current[64];
#else
Pose current[108];
#endif
void mixPose(Pose& out,const Pose& a,const Pose& b,int w){
    for(int i=0;i<9;i++)out.r[i]=int16_t(blend(a.r[i],b.r[i],w));
    out.t={int16_t(blend(a.t.x,b.t.x,w)),int16_t(blend(a.t.y,b.t.y,w)),int16_t(blend(a.t.z,b.t.z,w))};
}
[[maybe_unused]] void idlePose(Pose* out,const Pose* keys,int count,int tick){
    const int phase=tick<0?0:tick%50;
    const int key=phase/5,alpha=(phase%5)*256/5;
    for(int i=0;i<count;++i)
        mixPose(out[i],keys[key*count+i],keys[((key+1)%10)*count+i],alpha);
}
const Pose* walkingPose(){
    const auto& m=motion;
    const int count=header->joints;
    const Pose* idle=animation+m.Idle*count;
    if(!m.Weight)return idle;
    int weights[]={m.Forward,m.Back,m.Left,m.Right};
    int sum=0;
    for(int i=0;i<4 && m.RoadieWeight<256;i++)if(weights[i]){
        sum+=weights[i];
        const int ratio=weights[i]*256/sum;
        const int phase=m.Phase/2;
#ifdef ENG_PACKED_PLAYER
        const Pose *a=nullptr,*b=nullptr,*c=nullptr,*d=nullptr;
        if(m.JogWeight<256)preload::sample(i,m.Phase>>8,a,b);
        if(m.JogWeight>0){
            if(i)preload::sample(i+3,phase>>8,c,d);
            else{
                const Pose* jog=animation+66*count;
                c=jog+(phase>>8)*count;
                d=jog+((phase>>8)+1)%20*count;
            }
        }
#else
        const Pose* walk=animation+(50+i*40)*count;
        const Pose* jog=animation+(226+i*20)*count;
        const Pose* a=walk+(m.Phase>>8)*count;
        const Pose* b=walk+((m.Phase>>8)+1)%40*count;
        const Pose* c=jog+(phase>>8)*count;
        const Pose* d=jog+((phase>>8)+1)%20*count;
#endif
        for(int j=0;j<count;j++){
            Pose p;
            if(m.JogWeight<256)mixPose(p,a[j],b[j],m.Phase&255);
            if(m.JogWeight>0){
                Pose running;
                mixPose(running,c[j],d[j],phase&255);
                if(m.JogWeight==256)p=running;
                else mixPose(p,p,running,m.JogWeight);
            }
            if(sum==weights[i])current[j]=p;
            else mixPose(current[j],current[j],p,ratio);
        }
    }
    if(m.RoadieWeight){
        // All cycles start with the same planted foot. Preserve that contact
        // during a transition instead of restarting the run on button down.
        const int phase=m.Phase*16/40;
#ifdef ENG_PACKED_PLAYER
        const Pose* cycle=animation+50*count;
#else
        const Pose* cycle=animation+210*count;
#endif
        const Pose* a=cycle+(phase>>8)*count;
        const Pose* b=cycle+((phase>>8)+1)%16*count;
        for(int j=0;j<count;j++){
            Pose p;
            mixPose(p,a[j],b[j],phase&255);
            if(m.RoadieWeight==256)current[j]=p;
            else mixPose(current[j],current[j],p,m.RoadieWeight);
        }
    }
    if(m.Weight<256)for(int j=0;j<count;j++)mixPose(current[j],idle[j],current[j],m.Weight);
    return current;
}
const Pose* locomotionPose(){
    const auto& m=motion;
    if(!m.RaiseWeight)return walkingPose();
    const Pose* base=m.RaiseWeight<256?walkingPose():nullptr;
    const int count=header->joints;
#ifdef ENG_PACKED_PLAYER
    const Pose* aim=animation+86*count;
#else
    const Pose* aim=animation+306*count;
#endif
    const int lateral=m.Left+m.Right;
    const int ratio=m.Weight?lateral*256/m.Weight:0;
    const int forward=m.Back?1:0, side=m.Right?3:2;
    const int pitch=m.Pitch+165*m.Flash;
    const int sine=m.Wave(pitch), cosine=m.Wave(pitch+16384);
    // The two directional samples and the idle loop retain the phase of the
    // underlying locomotion even across rapid L2 presses.
    for(int j=0;j<count;j++){
        auto sample=[&](Pose& dst,int start,int frames,int phase){
            const Pose* cycle=aim+start*count+j;
            int frame=phase>>8;
            mixPose(dst,cycle[frame*count],cycle[((frame+1)%frames)*count],phase&255);
        };
        Pose p;
        if(m.Weight){
            sample(p,10+(ratio==256?side:forward)*8,8,m.Phase/5);
            if(ratio && ratio<256){
                Pose strafe;
                sample(strafe,10+side*8,8,m.Phase/5);
                mixPose(p,p,strafe,ratio);
            }
        }
        if(m.Weight<256){
            Pose idle;
            sample(idle,0,10,m.Idle*256/5);
            if(!m.Weight)p=idle;
            else mixPose(p,idle,p,m.Weight);
        }
        if(j>=header->upperBegin && j<header->upperEnd){
            // Pitch the chest, arms, hands and attached prop together before
            // skinning. Rotate the basis as well as the joint positions.
            for(int k=0;k<3;k++){
                int y=p.r[3+k],z=p.r[6+k];
                p.r[3+k]=int16_t((cosine*y-sine*z)>>10);
                p.r[6+k]=int16_t((sine*y+cosine*z)>>10);
            }
            int y=p.t.y-8*64,z=p.t.z-114*64;
            p.t.y=int16_t((8-m.Flash)*64+((cosine*y-sine*z)>>10));
            p.t.z=int16_t(114*64+((sine*y+cosine*z)>>10));
        }
        if(base)mixPose(current[j],base[j],p,m.RaiseWeight);
        else current[j]=p;
    }
    return current;
}

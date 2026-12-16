constexpr int nearZ=CampaignOpening::Near;
int lens;
const Pose* camera;
int fade;
int dot(const int16_t* m,int x,int y,int z){return m[0]*x+m[1]*y+m[2]*z;}
Vec apply(const Pose& p,Vec v,int shift){
    return {int16_t(p.t.x+(dot(p.r,v.x,v.y,v.z)>>shift)),
            int16_t(p.t.y+(dot(p.r+3,v.x,v.y,v.z)>>shift)),
            int16_t(p.t.z+(dot(p.r+6,v.x,v.y,v.z)>>shift))};
}
Point view(Vec p,int light){
    const auto* r=camera->r;
    int x=p.x-camera->t.x,y=p.y-camera->t.y,z=p.z-camera->t.z;
    return {dot(r+3,x,y,z)>>12,-(dot(r+6,x,y,z)>>12),dot(r,x,y,z)>>12,light*fade>>8};
}
void transform(unsigned actorIndex,const Actor& a,const Skin* vertices,const Pose* frames,int firstSample=0){
    int index=CampaignOpening::Sample(cursor,a.first,a.step);
    (void)actorIndex;
    const Pose* joints=frames+(index-firstSample)*a.joints;
    if(CampaignOpening::Interpolate(cursor,a.first,a.step,a.frames)){
        for(int j=0;j<a.joints;++j){
            const Pose& l=joints[j];
            const Pose& r=joints[j+a.joints];
            Pose& d=scratch->interpolated[j];
            for(int i=0;i<9;++i)d.r[i]=(l.r[i]+r.r[i])>>1;
            d.t={int16_t((l.t.x+r.t.x)>>1),int16_t((l.t.y+r.t.y)>>1),int16_t((l.t.z+r.t.z)>>1)};
        }
        joints=scratch->interpolated;
    }
    for(int i=0;i<a.vertices;++i){
        const auto& v=vertices[i];
        if(CampaignOpening::Prelit(a.kind)){
            Vec p=a.kind?apply(joints[v.first],v.a,CampaignOpening::SkinShift(a.kind)):v.a;
            int light=CampaignOpening::Light(cursor,a.kind,a.page,a.end,v.second,0,0,0,false);
            scratch->view[i]=view(p,light);
            continue;
        }
        const Pose& bone=joints[v.first];
        Vec p=apply(bone,v.a,CampaignOpening::SkinShift(a.kind));
        if(v.mix){
            Vec b=apply(joints[v.second],v.b,CampaignOpening::SkinShift(a.kind));
            p.x=CampaignOpening::Blend(p.x,b.x,v.mix);
            p.y=CampaignOpening::Blend(p.y,b.y,v.mix);
            p.z=CampaignOpening::Blend(p.z,b.z,v.mix);
        }
        int nz=dot(bone.r+6,v.nx,v.ny,v.nz)>>12;
        int ny=dot(bone.r+3,v.nx,v.ny,v.nz)>>12;
        int nx=dot(bone.r,v.nx,v.ny,v.nz)>>12;
        int light=CampaignOpening::Light(cursor,a.kind,a.page,a.end,v.second,nx,ny,nz,v.pad[0]!=0);
        scratch->view[i]=view(p,light);
    }
}


void frameCamera(){
    camera=cameras+cursor;
    lens=CampaignOpening::Lens(cursor);
    fade=CampaignOpening::Fade(cursor,playbackTicks());
}

int cx,cy,cz,snY,csY,focus,horizon,tilt,csP;
[[maybe_unused]] void bastiaoCamera(){
    cx=sim.CamX;cz=sim.CamZ;cy=sim.EyeHeight();
    tilt=sim.Pitch;csP=4096-(tilt*tilt>>13);
    snY=sim.Heading(0);csY=sim.Heading(64);
    horizon=sim.Peek?78:84;focus=sim.Peek?199:193;
    if(sim.Mode==Siege::Title){
        cx=460;cz=-1450;cy=495;horizon=71;focus=162;snY=-315;csY=974;
    }
}
// Reject only faces wholly beyond one frustum plane. The engine clips
// intersecting triangles and performs the perspective divide.
[[maybe_unused]] bool outsideCamera(const Point (&points)[4]){
    int outside=31;
    for(const auto& p:points){
        outside&=(p.x*focus < -160*p.z?1:0) | (p.x*focus > 160*p.z?2:0)
               | (p.y*focus < -horizon*p.z?4:0) | (p.y*focus > (240-horizon)*p.z?8:0)
               | (p.z<32?16:0);
        if(!outside)return false;
    }
    return true;
}
Point view(int x,int y,int z){
    int dx=x-cx,dz=z-cz;
    int depth=(dz*csY+dx*snY)>>10,down=cy-y;
    return {(dx*csY-dz*snY)>>10,(down*csP+depth*tilt)>>12,
            (depth*csP-down*tilt)>>12,0,0};
}
void project(Point& p){
    p.x=clamp(160+p.x*focus/p.z,-300,620);
    p.y=clamp(horizon+p.y*focus/p.z,-125,365);
}
int shade(int rgb,int light,int depth){
    int fog=clamp((depth-510)/11,0,202);
    int out=0;
    for(int i=0;i<24;i+=8){
        int c=((rgb>>i)&255)*light/128;
        int mist=(0x826c5d>>i)&255;
        out|=clamp(c+((mist-c)*fog>>8),0,255)<<i;
    }
    return out;
}

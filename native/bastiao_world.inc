void box(int x,int y,int z,int w,int h,int d,int rgb,int tile=4,int angle=0,int bias=0){
    Point mid=view(x,y,z);
    int radius=(w+d)/2;
    if(mid.z+radius<32 || ab(mid.x)>mid.z+radius*2)return;
    int s=sn(angle),c=sn(angle+64);
    int eyeX=((cx-x)*c-(cz-z)*s)>>10,eyeZ=((cz-z)*c+(cx-x)*s)>>10;
    Point v[8];
    for(int j=0;j<4;j++){
        int dx=(j&1)?w/2:-w/2,dz=(j&2)?d/2:-d/2;
        v[j]=view(x+((dx*c+dz*s)>>10),y+h/2,z+((dz*c-dx*s)>>10));
        v[j+4]=v[j];v[j+4].y+=h;
    }
    if(eyeZ<-d/2)face(v[0],v[1],v[5],v[4],rgb,tile,119,bias);
    if(eyeZ>d/2)face(v[3],v[2],v[6],v[7],rgb,tile,104,bias);
    if(eyeX<-w/2)face(v[2],v[0],v[4],v[6],rgb,tile,83,bias);
    if(eyeX>w/2)face(v[1],v[3],v[7],v[5],rgb,tile,146,bias);
    if(cy>y+h/2)face(v[2],v[3],v[1],v[0],rgb,tile,167,bias);
    if(cy<y-h/2)face(v[0+4],v[5],v[7],v[6],rgb,tile,68,bias);
}
void rig(int id,int x,int y,int z,int a,int tile=4,int offset=0){
    const auto& p=parts[id-1];
    box(sim.Px+((x*csY+z*snY)>>10),y,sim.Pz+((z*csY-x*snY)>>10),p.w,p.h,p.d,p.rgb,tile,a,offset);
}
// Eight facets with tapered waist and a bevel above the seam.
void shell(int x,int y,int z,int w,int h,int d,int rgb,int tile,int bias){
    int px=sim.Px+((x*csY+z*snY)>>10),pz=sim.Pz+((z*csY-x*snY)>>10);
    Point ring[3][8];
    for(int j=0;j<8;j++){
        int lx=sn(16+j*32)*w/1900,lz=sn(80+j*32)*d/1900;
        int dx=(csY*lx+snY*lz)>>10,dz=(csY*lz-snY*lx)>>10;
        ring[0][j]=view(px+dx*4/5,y-h/2,pz+dz*4/5);
        ring[1][j]=view(px+dx,y+h/5,pz+dz);
        ring[2][j]=view(px+dx*2/3,y+h/2,pz+dz*2/3);
    }
    for(int j=0;j<8;j++){
        int k=(j+1)&7;
        int light=clamp(119+sn(32*j+24)/24,70,166);
        for(int r=0;r<2;r++){
            Point a=ring[r+1][j],b=ring[r+1][k],d0=ring[r][j];
            if(a.z>0 && b.z>0 && (b.x*a.z-a.x*b.z)>-8)continue;
            face(a,b,ring[r][k],d0,rgb,r?0:tile,light+r*32,bias);
        }
    }
    if(cy>y+h/2){
        auto* t=ring[2];
        face(t[0],t[1],t[2],t[3],rgb,0,144,bias);
        face(t[0],t[3],t[4],t[7],rgb,0,144,bias);
        face(t[4],t[5],t[6],t[7],rgb,0,144,bias);
    }
}
void gear(int x,int y,int z,int w,int h,int d,int color,int tile=0,int bias=-9){
    box(sim.Px+((x*csY+z*snY)>>10),y,sim.Pz+((z*csY-x*snY)>>10),w,h,d,color,tile,sim.Yaw,bias);
}
void hero(){
    int a=sim.Yaw;
    int stride=(ab(sim.Vx)+ab(sim.Vz)>0)?sn(sim.Step*2)*21/1024:0;
    int crouch=sim.Cover>=0&&!sim.Peek?46:(sim.Sprint>0?29:0);
    int y=116-crouch+ab(stride)/5;
    if(Siege::Length(cx-sim.Px,cz-sim.Pz)<92||sim.Mode==Siege::Title)return;
    int lean=sim.Peek?sim.Side*6:0;
    int neck=sim.Sprint>0?23:9;
    // Charcoal undersuit, brass collar, reinforced blue-steel pauldrons.
    shell(lean,y,0,81,83,51,0x37414b,1,-7);
    shell(lean,y+34,4,63,19,58,0x84372a,0,-8);
    shell(lean,y+55,neck,38,39,43,0x394653,4,-8);
    shell(lean,y+63,neck,44,30,46,0x4a5a66,1,-9);
    gear(lean,y+54,neck-21,31,6,5,0x1c232b,0,-12);
    gear(lean,y+66,neck-21,8,16,5,0x323a42,0,-12);
    for(int j=0;j<2;j++){
        int side=j*2-1;
        gear(lean+side*20,y+53,neck,8,19,20,0x282d32,1);
        int arm=side==sim.Side?5:side*stride/2;
        shell(lean+side*44,y-13,arm,31,47,35,0x332e2b,1,-6);
        shell(lean+side*43,y+13,arm,44,44,55,0x475c6d,4,-9);
        gear(lean+side*43,y+10,arm-26,28,6,5,0xd59953,0,-10);
        gear(lean+side*43,y+2,arm-25,29,6,5,0x252b32,0,-10);
        rig(7+j*3,side*19,48-crouch/3,side*stride,a,4,-5);
        rig(8+j*3,side*19,17+(side*stride>0?6:0),side*stride,a,1,-5);
        gear(lean+side*22,y+3,-33,10,57,20,0x626e76,4,-10);
        gear(lean+side*16,y+25,-34,7,16,16,0xbf874a,0,-11);
    }
    gear(lean,y,-29,41,60,24,0x25292d,1,-9);
    gear(lean,y+6,-43,32,24,6,0x12191e,0,-12);
    for(int i=0;i<4;i++)gear(lean,y+14-i*5,-47,23-i*3,3,2,i*25<sim.Health?ice:0x3e3739,0,-14);
    gear(lean,y-20,-41,25,16,9,0x56616a,1,-12);
    int hand=sim.Side*61+lean,raise=sim.Peek?14:-5;
    gear(hand,y+raise,46,24,28,98,0x33353d,1,-6);
    gear(hand,y+raise+16,52,17,8,78,0x75848a,4,-7);
    gear(hand,y+raise+16,11,8,5,5,sim.Hot?gold:ice,0,-8);
    gear(hand,y+raise,103,17,17,28,0x141d26,4,-5);
    if(sim.Flash) {
        gear(hand,y+raise,123,9+sim.Flash*6,25,30,ice,7,-5);
        gear(hand,y+raise,153,5,5,62,ivory,0,-4);
    }
    box(sim.Px,2,sim.Pz,103,2,74,0x191818,0,a,2);
}
void turbine(){
    int angle=clamp(sim.Phase-118,0,32);
    for(int j=0;j<16;j++){
        int a=j*16-angle,b=a+16;
        int x1=sn(a)*270/1024,z1=sn(a+64)*270/1024;
        int x2=sn(b)*270/1024,z2=sn(b+64)*270/1024;
        if(x1*cx+z1*cz<0)continue;
        int lit=116+sn(a+48)/23;
        face(view(x1,375,z1),view(x2,375,z2),view(x2,0,z2),view(x1,0,z1),0x38444a,1,lit);
        face(view(x1,329,z1),view(x2,329,z2),view(x2,305,z2),view(x1,305,z1),sim.Flags==3?ice:0xff893d,7,lit,-3);
        face(view(x1,408,z1),view(x2,408,z2),view(x2,375,z2),view(x1,375,z1),0xb89265,4,lit);
        if(!(j&1)){
            box(x1,428,z1,76,66,67,0x595e5c,4,a);
            box(x1,190,z1,40,243,40,0x6a7271,4,a,-2);
        }
        int mx=sn(a)*605/1024,mz=sn(a+64)*605/1024;
        int nx=sn(b)*605/1024,nz=sn(b+64)*605/1024;
        face(view(mx,4,mz),view(nx,4,nz),view(nx*3/4,4,nz*3/4),view(mx*3/4,4,mz*3/4),0xb47947,6,128,56);
    }
}
void arena(){
    turbine();
    // The deck stays behind the actors in the ordering table. Subdivision limits affine stretch.
    for(int z=-1600;z<1600;z+=400)for(int x=-1600;x<1600;x+=400){
        face(view(x,0,z+400),view(x+400,0,z+400),view(x+400,0,z),view(x,0,z),
            ((x+z)/400)&1?0x635c53:0x72685b,3,128,246);
    }
    for(int i=0;i<16;i++){
        const auto& p=parts[13+i];
        int x=sim.Bx[i],z=sim.Bz[i],y=p.y;
        if(i==9)continue;
        if(i==15)y+=sim.Drain*4;
        box(x,y,z,p.w,p.h,p.d,p.rgb,i==9?1:2);
        if(i<8){
            int a=i*32;
            face(view(x-92,138,z+20),view(x+92,138,z+20),view(x+92,138,z-20),view(x-92,138,z-20),sim.Phase>=93?0xff7633:0xb9a57e,6,140,-1);
            int tx=sn(a)*815/1024,tz=sn(a+64)*815/1024;
            face(view(tx-76,2,tz+23),view(tx+76,2,tz+23),view(tx+76,2,tz-23),view(tx-76,2,tz-23),sim.Phase>=93?0xff833c:0xc7b691,6,128,12);
        }
    }
    for(int side=-1;side<=1;side+=2){
        bool on=sim.Flags&(side<0?1:2);
        int color=on?ice:gold;
        box(side*1310,70,0,56,140,55,0x373736,1);
        box(side*1310,149,0,61,24,62,color,7);
        box(side*1310,187,on?19:-19,12,64,12,ivory,0);
        box(side*1310,216,on?19:-19,59,15,15,color,0);
        for(int k=0;k<6;k++){
            int x=side*1310,z=-1200+k*170;
            face(view(x-9,2,z+48),view(x+9,2,z+48),view(x+9,2,z-48),view(x-9,2,z-48),0xd7aa69,0,128,12);
        }
    }
    for(int i=0;i<4;i++){
        int x=sim.Ex[i],z=sim.Ez[i];
        if(sim.Life[i]>0){
            bool ram=i%2;
            int y=ram?84:115+sn(sim.Time*3)*10/1024;
            int alert=sim.Wind[i]<18;
            box(x,2,z,101,2,84,0x211e1b,0);
            box(x,y,z,ram?68:92,ram?111:78,67,alert?0xf07b34:0xa93826,1);
            box(x,y+38,z,ram?72:99,alert?26:15,73,alert?0xffe4a1:0xf66c30,7,0,-2);
            box(x,y+63,z,48,29,46,0x352928,4);
            for(int sign=-1;sign<=1;sign+=2){
                box(x+sign*47,y+alert*25,z,27,ram?77:49,48,0x4d3736,4);
                if(ram)box(x+sign*21,23,z+sign*sn(sim.Time*6)/70,29,46,39,0x302a27,1);
            }
        }
        if(sim.Flight[i])box(sim.Ax[i],121,sim.Az[i],65,23,35,0xff7b39,7,sim.Time*4,-3);
    }
}
void skyline(){
    for(int i=60;i<=74;i++){
        auto p=parts[i-1];
        if(i==65||i==71||i==66||i==72)continue;
        if(i==60||i==61){
            int z=i==60?1600:-1600;
            for(int x=-1600;x<1600;x+=400)
                face(view(x,p.h,z),view(x+400,p.h,z),view(x+400,0,z),view(x,0,z),0x474143,5,128,8);
        }else if(i==62||i==68){
            int x=i==62?-1600:1600;
            for(int z=-1600;z<1600;z+=400)
                face(view(x,p.h,z),view(x,p.h,z+400),view(x,0,z+400),view(x,0,z),0x463d39,5,112,8);
        }else box(p.x,p.y,p.z,p.w,p.h,p.d,p.rgb,2);
    }
    // Distant foundry stacks use a single silhouette plane each.
    for(int i=-4;i<=4;i++)for(int k=-1;k<=1;k+=2){
        int h=520+((i*i*137+k*113+439)%620),x=i*495-148,z=k*1930;
        face(view(x,h,z),view(x+303,h,z),view(x+303,0,z),view(x,0,z),0x393533,5,104,34);
        face(view(z,h,x),view(z,h,x+300),view(z,0,x+300),view(z,0,x),0x453d3b,5,98,34);
        if(i%2==0)face(view(x+25,h+235,z),view(x+92,h+235,z),view(x+92,h,z),view(x+25,h,z),0x3a3937,1,92,34);
    }
}

namespace Engrenagens {
    // Centimetres, 256 units per turn, 30 simulation ticks per second. +Z is forward.
    public sealed class Siege {
        public const int X=1, Circle=2, Square=4, Triangle=8, L1=16, R1=32, L2=256, R2=512;
        public const int L3=64, R3=128, Start=16384, Select=32768;
        public const int Title=0, Battle=1, Pause=2, Lost=3, Won=4;
        public const int Limit=9000, Period=150, Count=16;
        public int Mode, Time, Attempts, Previous, Px, Pz, Yaw, Vx, Vz, Step, Side, Shoulder;
        public int Health, Heat, Cooldown, Flash, Hurt, Sprint, Flags, Cover=-1, Nx, Nz;
        public int CamX, CamZ, Target, Wave, Event, Phase, Frags, Drain, Lock, Sector, Downs, Beat;
        public int Turn, Pitch, RemainderX, RemainderZ;
        public bool Peek, Hot;
#if __cplusplus
        int Bx[Count],Bz[Count],W[Count],D[Count];
        int Ex[4],Ez[4],Life[4],Wind[4],Ax[4],Az[4],Dx[4],Dz[4],Flight[4];
#else
        public int[] Bx=new int[Count], Bz=new int[Count], W=new int[Count], D=new int[Count];
        public int[] Ex=new int[4], Ez=new int[4], Life=new int[4], Wind=new int[4];
        public int[] Ax=new int[4], Az=new int[4], Dx=new int[4], Dz=new int[4], Flight=new int[4];

#endif
        public static int Abs(int v) { return v<0?-v:v; }
        public static int Clamp(int v,int lo,int hi) { return v<lo?lo:(v>hi?hi:v); }
        public static int Length(int x,int z) {
            int a=Abs(x), b=Abs(z);
            return a>b?a+3*b/8:b+3*a/8;
        }
        public static int Sin(int a) {
            int n=a&127;
            int v=n*(128-n);
            return ((a&128)==0?1:-1)*((v*(3174+v*922/4096))>>14);
        }
        public void Block(int i,int x,int z,int w,int d) {
            Bx[i]=x; Bz[i]=z; W[i]=w; D[i]=d;
        }
        public void Wheel() {
            Phase=Time%Period;
            int a=Time/Period*32+Clamp(Phase-118,0,32);
            for(int i=0;i<8;i++) Block(i,Sin(a+32*i)*600/1024,-Sin(a+32*i+64)*600/1024,106,106);
        }
        public void Spawn(int i,int x,int z) {
            Ex[i]=x; Ez[i]=z; Life[i]=i%2==0?5:4; Wind[i]=54+13*i; Flight[i]=0;
        }
        public void Begin() {
            Attempts++; Mode=Battle; Time=0; Px=0; Pz=-1350; Health=100; Cover=-1;
            Turn=Pitch=RemainderX=RemainderZ=0;
            Vx=Vz=Yaw=Step=Heat=Flash=Cooldown=Hurt=Sprint=Flags=Wave=Event=Frags=Drain=Lock=Sector=Downs=Beat=Nx=Nz=0;
            Hot=Peek=false; Target=-1; Side=1; Shoulder=84;
            Wheel();
            Block(8,0,-1040,192,40); Block(9,0,0,254,254);
            Block(10,-1010,-590,154,46); Block(11,1010,-590,154,46);
            Block(12,-1010,590,154,46); Block(13,1010,590,154,46);
            Block(14,0,1030,196,40); Block(15,0,1570,160,20);
            for(int i=0;i<4;i++){
                Life[i]=Wind[i]=Flight[i]=Ex[i]=Ez[i]=Ax[i]=Az[i]=Dx[i]=Dz[i]=0;
            }
            Spawn(0,-355,-724); Spawn(1,415,-695);
            Camera();
        }
        public int Button(int key) { return (Previous&key)!=0?1:0; }
        public bool Inside(int i,int x,int z,int pad) {
            return Abs(x-Bx[i])<W[i]+pad && Abs(z-Bz[i])<D[i]+pad;
        }
        public int Near(int x,int z,int pad) {
            for(int i=0;i<Count;i++) if(Inside(i,x,z,pad)) return i;
            return -1;
        }
        // Each expanded box is disjoint from its neighbours, even halfway through a turn.
        public void Resolve() {
            Px=Clamp(Px,-1510,1510); Pz=Clamp(Pz,-1510,1510);
            for(int i=0;i<Count;i++){
                if(!Inside(i,Px,Pz,37)) continue;
                int dx=Px-Bx[i], dz=Pz-Bz[i];
                if(W[i]-Abs(dx)<D[i]-Abs(dz)) Px=Bx[i]+(dx<0?-1:1)*(W[i]+37);
                else Pz=Bz[i]+(dz<0?-1:1)*(D[i]+37);
            }
        }
        public void Stick(int i) {
            int x=Px-Bx[i], z=Pz-Bz[i];
            Nx=Nz=0;
            if(W[i]-Abs(x)<D[i]-Abs(z)) Nx=x<0?-1:1;
            else Nz=z<0?-1:1;
            Cover=i; Vx=Vz=Sprint=0; Event=1;
            Slide(0,0);
        }
        public void Slide(int vx,int vz) {
            int i=Cover;
            Px=Bx[i]+(Nx==0?Clamp(Px-Bx[i]+vx,8-W[i],W[i]-8):Nx*(W[i]+37));
            Pz=Bz[i]+(Nz==0?Clamp(Pz-Bz[i]+vz,8-D[i],D[i]-8):Nz*(D[i]+37));
        }
        public void Camera() {
            int len=Peek?190:(Sprint>0?298:245);
            int s=Heading(0),c=Heading(64);
            int x=(Shoulder*c-len*s)/1024,z=(-Shoulder*s-len*c)/1024;
            CamX=Px; CamZ=Pz;
            for(int j=1;j<=15;j++){
                int tx=Px+x*j/15,tz=Pz+z*j/15;
                if(Abs(tx)>1570 || Abs(tz)>1570 || Near(tx,tz,17)>=0) break;
                CamX=tx; CamZ=tz;
            }
        }
        // Signed stick coordinates are positive right and forward/up. A circular
        // dead zone is remapped continuously. Diagonals are capped to unit length.
        public static int Radius(int x,int y) {
            int n=x*x+y*y, r=0;
            for(int bit=128;bit!=0;bit>>=1) {
                int candidate=r+bit;
                if(candidate*candidate<=n) r=candidate;
            }
            return r;
        }
        public static int Axis(int value,int radius,int dead) {
            if(radius<=dead) return 0;
            return value*127*(Clamp(radius,dead,127)-dead)/(radius*(127-dead));
        }
        public static int Curve(int v,int limit) {
            return v*(42+Abs(v))*limit/(127*169);
        }
        // Fractional yaw keeps slow corrections responsive without floating point.
        public int Heading(int offset) {
            int a=Yaw+offset;
            return Sin(a)+((Sin(a+1)-Sin(a))*(Turn&255)>>8);
        }
        public int EyeHeight() {
            int len=Peek?190:(Sprint>0?298:245);
            int height=Peek?190:(Sprint>0?185:205);
            return height-Pitch*len/4096;
        }
        public void Move(int press,int lx,int ly,int rx,int ry) {
            Peek=Button(L2)!=0;
            int look=Radius(rx,ry);
            int horizontal=Axis(rx,look,14), vertical=Axis(ry,look,14);
            Turn=(Turn+Curve(horizontal,Peek?512:1280))&65535;
            Yaw=Turn>>8;
            Pitch=Clamp(Pitch+Curve(vertical,Peek?66:134),-1610,1240);
            if((press&L1)!=0) Pitch=0;
            int walk=Radius(lx,ly);
            int h=Axis(lx,walk,18), f=Axis(ly,walk,18);
            if((press&(R3|Square))!=0) Side=-Side;
            if((press&Circle)!=0){ Cover=-1; Sprint=0; }
            if((press&X)!=0 && Cover<0){
                int near=Near(Px,Pz,122);
                if(near>=0 && near!=15) Stick(near);
            }
            if((press&L3)!=0 && f>44 && !Peek) {
                Cover=-1; Sprint=1; Event=2;
            }
            if(Peek || Button(R2)!=0 || f<25) Sprint=0;
            Shoulder+=Clamp(Side*84-Shoulder,-16,16);
            int s=Heading(0), c=Heading(64);
            int speed=Sprint>0?23:(Peek?7:12);
            // Carry sub-centimetre movement rather than losing small deflections.
            int ix=(s*f+c*h)*speed+RemainderX, iz=(c*f-s*h)*speed+RemainderZ;
            int dx=ix/130048, dz=iz/130048;
            RemainderX=ix-dx*130048; RemainderZ=iz-dz*130048;
            if(h==0 && f==0) RemainderX=RemainderZ=0;
            Vx+=Clamp(dx-Vx,-4,4); Vz+=Clamp(dz-Vz,-4,4);
            if(Cover>=0) Slide(Vx,Vz);
            else { Px+=Vx; Pz+=Vz; }
            Resolve();
            Step=(Step+Length(Vx,Vz))&255;
            Camera();
        }
        public bool Clear(int x,int z,int u,int v,int ignore) {
            int dx=u-x,dz=v-z;
            int n=Length(dx,dz)/54+1;
            int ix=dx*256/n,iz=dz*256/n;
            for(int j=1;j<n;j++){
                int b=Near(x+((ix*j)>>8),z+((iz*j)>>8),0);
                if(b>=0 && b!=ignore) return false;
            }
            return true;
        }
        public void Hit(int damage) {
            if(Hurt>0) return;
            Hurt=23; Health=Clamp(Health-damage,0,100); Event=5;
        }
        public void Fight() {
            if(Hurt>0) Hurt--;
            if(Cooldown>0) Cooldown--;
            if(Flash>0) Flash--;
            if(Cooldown<4) Heat=Clamp(Heat-(Cover>=0&&!Peek?5:1),0,100);
            if(Heat<26) Hot=false;
            if(Hurt==0 && Health<100 && ((Cover>=0 && !Peek && Time%6==0) || (Flash==0 && Time%45==0))) Health++;
            Target=-1;
            int best=9000;
            int s=Heading(0),c=Heading(64);
            for(int i=0;i<4;i++){
                if(Life[i]<=0) continue;
                int x=Ex[i]-Px,z=Ez[i]-Pz;
                int ahead=(s*x+c*z)/1024;
                int error=Abs((c*x-s*z)/1024-Shoulder);
                int elevation=Abs(ahead*Pitch/4096);
                if(elevation>44+ahead/12) continue;
                int score=error*4+ahead+elevation*2;
                if(ahead>0 && error<80+ahead/(Peek?3:5) && score<best && Clear(Px,Pz,Ex[i],Ez[i],Peek?Cover:-1)){
                    best=score; Target=i;
                }
            }
            if(Button(R2)!=0 && (Cover<0 || Peek) && Cooldown==0 && !Hot) {
                Flash=3; Cooldown=6; Heat+=16; Event=3; Sprint=0;
                if(Heat>=100){Heat=100;Hot=true;}
                if(Target>=0){
                    Life[Target]--;
                    if(Life[Target]==0){Frags++;Event=4; if(Lock>0)Downs++;}
                }
            }
            if(Wave==0 && (Pz>-1010 || Abs(Px)>270 || Flash!=0 || Peek)) Wave=1;
            for(int i=0;i<4;i++){
                if(Flight[i]>0){
                    Flight[i]--; Ax[i]+=Dx[i]; Az[i]+=Dz[i];
                    if(Near(Ax[i],Az[i],0)>=0) Flight[i]=0;
                    else if(Length(Ax[i]-Px,Az[i]-Pz)<72){ Hit(17); Flight[i]=0; }
                }
                if(Life[i]==0 || Wave==0) continue;
                int x=Px-Ex[i],z=Pz-Ez[i],dist=Length(x,z)+1;
                if(i%2==0){
                    if(Wind[i]>0) Wind[i]--;
                    if(Wind[i]==16) Event=6;
                    if(Wind[i]==0){
                        Wind[i]=79;
                        Ax[i]=Ex[i]; Az[i]=Ez[i]; Flight[i]=96;
                        Dx[i]=x*25/dist; Dz[i]=z*25/dist;
                    }
                } else if(dist<162){
                    if(Wind[i]>18) Wind[i]=18;
                    if(Wind[i]==18) Event=6;
                    if(--Wind[i]<=0){
                        Hit(18); Wind[i]=50; Cover=-1; Px+=x*105/dist; Pz+=z*105/dist; Resolve(); Camera();
                        Ex[i]-=x*75/dist; Ez[i]-=z*75/dist;
                    }
                } else {
                    Wind[i]=28;
                    int vx=x*7/dist,vz=z*7/dist;
                    int block=Near(Ex[i]+vx,Ez[i]+vz,26);
                    if(block>=0) {
                        int dir=i==1?1:-1;
                        if(Abs(Ex[i]-Bx[block])-W[block]>Abs(Ez[i]-Bz[block])-D[block]){
                            vx=Ex[i]>Bx[block]?3:-3; vz=dir*6;
                        } else { vz=Ez[i]>Bz[block]?3:-3; vx=-dir*6; }
                    }
                    Ex[i]=Clamp(Ex[i]+vx,-1490,1490); Ez[i]=Clamp(Ez[i]+vz,-1490,1490);
                }
            }
        }
        // Three assaults per relay. The next breach advances on a clock, so a
        // straggler on the far side of the wheel can never soft-lock the route.
        public void Reinforce() {
            int side=Sector==1?-1:1;
            int lane=side*1310;
            int slot=Beat%2==0?2:0;
            Spawn(slot,lane+side*105,1240);
            Spawn(slot+1,lane-side*38,850);
            Event=6;
        }
        public void Tick(int pad,int lx=0,int ly=0,int rx=0,int ry=0) {
            int press=pad&~Previous; Previous=pad; Event=0;
            if(Mode==Title || Mode==Lost || Mode==Won){
                if((press&(Start|X))!=0) Begin();
                return;
            }
            if((press&Start)!=0){Mode=Mode==Battle?Pause:Battle;return;}
            if(Mode==Pause) return;
            int x=0,z=0;
            if(Cover>=0){x=Bx[Cover];z=Bz[Cover];}
            Time++; Wheel();
            if(Phase==93) Event=7;
            if(Phase==118) Event=8;
            if(Cover>=0 && (press&Circle)==0){ Px+=Bx[Cover]-x; Pz+=Bz[Cover]-z; }
            Move(press,lx,ly,rx,ry); Fight();
            if(Lock>0){
                Lock--;
                if(Lock>0 && Lock%660==0){Beat++; Reinforce();}
                if(Lock==0){
                    Event=10;
                    if(Flags==3){Spawn(0,-355,1310);Spawn(1,459,1320);}
                }
            }
            if(Flags==3 && Lock==0 && Drain<90)Drain++;
            if((press&Triangle)!=0 && Lock==0){
                int bit=Px<0?1:2;
                if(Length(Abs(Px)-1310,Pz)<185 && (Flags&bit)==0){
                    Flags|=bit; Sector=bit; Wave++; Beat=Downs=0; Lock=1980;
                    Reinforce(); Event=9;
                } else if(Drain>=90 && Abs(Px)<200 && Pz>1230) Mode=Won;
            }
            if(Health<=0 || Time>=Limit) Mode=Lost;
        }
    }
#if __cplusplus
    ;
#endif
}

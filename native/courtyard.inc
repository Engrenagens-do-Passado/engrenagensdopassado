// Fixed heading for the left-stick test. Keep the ground, shadows and
// skinned character in the same projection. Coordinates here are in 1/64.
namespace yard {
constexpr int lens=252, horizon=76, eye=150, distance=304;
unsigned triangles=0, peak=0;
Point project(int x,int y,int z){
    int depth=z-motion.CameraZ+distance*64;
    return {160+(x-motion.CameraX-25*64)*lens/depth,horizon+(eye*64-y)*lens/depth,depth,0,0};
}
Point world(int x,int y,int z){return project(x*64,y*64,z*64);}
psyqo::Color rgb(int color){
    return {{.r=uint8_t(color>>16),.g=uint8_t(color>>8),.b=uint8_t(color)}};
}
void tri(Point a,Point b,Point c,int shade,int bucket){
    if((a.x<0 && b.x<0 && c.x<0)||(a.x>=320 && b.x>=320 && c.x>=320)||
       (a.y<0 && b.y<0 && c.y<0)||(a.y>=240 && b.y>=240 && c.y>=240))return;
    auto* frag=ctx->TryReserveTriangle();
    if(!frag){++dropped;return;}
    frag->primitive=psyqo::Prim::Triangle(rgb(shade));
    frag->primitive.setPointA(vertex(a)).setPointB(vertex(b)).setPointC(vertex(c));
    check(ctx->Insert(*frag,bucket));
    ++triangles;
}
void panel(Point a,Point b,Point c,Point d,int shade,int bucket){
    tri(a,b,c,shade,bucket);
    tri(c,b,d,shade,bucket);
}
void wall(int x,int y,int z,int w,int h,int shade,int bucket){
    panel(world(x,y+h,z),world(x+w,y+h,z),world(x,y,z),world(x+w,y,z),shade,bucket);
}
void slab(int x,int z,int w,int d,int shade,int bucket){
    // Everything nearer than this is below the bottom of the image.
    int nearZ=motion.CameraZ/64-distance+226;
    if(z+d<=nearZ)return;
    int front=z<nearZ?nearZ:z;
    panel(world(x,0,front),world(x+w,0,front),world(x,0,z+d),world(x+w,0,z+d),shade,bucket);
}
void sky(){
    for(int i=0;i<2;i++){
        auto* f=ctx->TryReserveGouraud();
        check(f!=nullptr);
        auto& t=f->primitive;
        t=psyqo::Prim::GouraudTriangle(rgb(i?0xf2d1a3:0x566674));
        t.setColorB(rgb(0x566674)).setColorC(rgb(0xf2d1a3));
        t.setPointA(vertex({i*320,i*103})).setPointB(vertex({320,0})).setPointC(vertex({0,103}));
        check(ctx->Insert(*f,255));
    }
    // Chimneys across the valley and a closer line of buttresses.
    for(int i=-8;i<=8;i++){
        int x=i*260, h=225+((i*73)&127);
        wall(x,0,2200,244,h,0x827b74,254);
        if(i%2==0){
            wall(x+90,h,2200,58,165,0x716e6c,254);
            wall(x+80,h+150,2200,78,18,0x716e6c,254);
        }
    }
    for(int i=-6;i<=6;i++){
        int x=i*220-110;
        wall(x,0,1210,220,186,0x53585b,253);
        wall(x+10,88,1210,17,169,0x474d51,252);
        wall(x+34,158,1210,168,10,0xbd9b72,252);
        wall(x+22,186,1210,195,8,0x938778,252);
    }
}
void parapet(){
    for(int i=-3;i<=3;i++){
        int x=i*192-96;
        wall(x,0,720,192,110,0x414345,237);
        wall(x+10,18,720,172,74,0x32363a,236);
        wall(x+10,76,720,172,16,0x282e32,235);
        wall(x,102,720,192,8,0x90877c,234);
        wall(x-14,0,715,28,137,0x585856,233);
        wall(x-18,129,715,36,10,0xa39882,232);
        wall(x-8,83,715,16,25,0x201e1d,232);
        wall(x-4,87,715,8,16,0xffb661,231);
    }
    for(int side=-1;side<=1;side+=2){
        int x=side*592;
        // The side walls stay outside the walkable area.
        int nearZ=motion.CameraZ/64-distance+100;
        for(int z=-960;z<720;z+=240){
            if(z+240<=nearZ)continue;
            int s=z<nearZ?nearZ:z;
            if(ab(x-25-motion.CameraX/64)*lens>(z+240-motion.CameraZ/64+distance)*162)continue;
            auto strip=[&](int bottom,int top,int color,int order){
                panel(world(x,top,s),world(x,top,z+240),world(x,bottom,s),world(x,bottom,z+240),color,order);
            };
            strip(0,98,0x363d43,230);
            strip(86,98,0x807b73,229);
            strip(9,23,0x20272c,229);
            if(z>=nearZ)wall(x-19,0,z,38,123,0x46494c,228);
        }
    }
}
void render(){
    triangles=0;
    sky();
    parapet();
    // Dark mortar, staggered paving, brass lane inlays and distance marks.
    panel({0,horizon},{320,horizon},{0,240},{320,240},0x303439,251);
    for(int j=-6;j<5;j++){
        int z=j*144;
        if(z+144<motion.CameraZ/64-78)continue;
        for(int i=-4;i<=3;i++){
            int x=i*192+(j&1)*96;
            int tone=(i*13+j*7)&3;
            int color=0x555659+tone*0x030302;
            slab(x+1,z+1,189,141,color,250);
        }
        for(int side=-1;side<=1;side+=2){
            slab(side*204-9,z,18,144,0x292f33,248);
            slab(side*204-2,z,4,144,0xc49a63,247);
            slab(side*178-11,z+8,22,6,0xbab4a4,247);
        }
        slab(-5,z+32,10,56,0x89877e,247);
    }
    for(int i=-4;i<4;i++)slab(i*144,-632,120,11,0xbb8b53,247);
    for(int ring=0;ring<2;ring++){
        int w=ring?34:52, d=ring?38:52;
        Point centre=project(motion.X,0,motion.Z);
        Point last=project(motion.X+w*64,0,motion.Z);
        for(int j=1;j<=10;j++){
            Point next=project(motion.X+w*sn(64+256*j/10)/16,0,motion.Z+d*sn(256*j/10)/16);
            tri(centre,last,next,ring?0x22272b:0x393b3e,222-ring);
            last=next;
        }
    }
    if(triangles>peak)peak=triangles;
}
}

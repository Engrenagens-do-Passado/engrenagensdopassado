// Shared route timing and camera. The platform provides pathLog.
enum Route {None,Combat,Training};
Route route=None;
constexpr int prompt=294;
int dialogueStart=202;
int elapsed=0,age=-1,response=-1,lastButtons=0;
unsigned seen=0;
bool waiting=false,done=false;

// The launcher converts S02's absolute Matinee track and its attached POI to
// the platform's native byte order. No replay timestamps in camera evaluation.
struct Impact {
    int16_t pitch,yaw,roll,right,up,wide,focus;
    uint16_t mask;
};
struct InterestTrack {
    uint8_t tag[4];
    uint16_t lead,window,frames,lens,sceneStart;
    int16_t target[55][3];
    Impact impacts[120];
    uint8_t motors[120][2];
    bool valid() const {
        return tag[0]=='P' && tag[1]=='O' && tag[2]=='I' && tag[3]=='2' &&
            frames==55 && window>=frames && window<=900 && lead>0 && lead<3600 &&
            lens>=160 && lens<=640 && sceneStart+120<=window;
    }
};
static_assert(sizeof(Impact)==16 && sizeof(InterestTrack)==2504);
Impact impact{};
unsigned impactMask=0, motorSmall=0, motorLarge=0;
const InterestTrack* flyby=nullptr;
int eventFrame=-1;

void updateInterest(){
    eventFrame=flyby?motion.HallTicks-int(flyby->lead):-1;
    impact={};
    impactMask=motorSmall=motorLarge=0;
    motion.EventActive=false;
    if(!flyby || eventFrame<0 || eventFrame>=flyby->window)return;
    const int scene=eventFrame-flyby->sceneStart;
    if(scene>=0 && scene<120){
        motorSmall=flyby->motors[scene][0];
        motorLarge=flyby->motors[scene][1];
        impact=flyby->impacts[scene];
        impactMask=impact.mask;
    }
    const auto* p=flyby->target[clamp(scene,0,flyby->frames-1)];
    motion.TrackEvent(p[0],p[1],p[2]);
}

bool tick(int buttons,bool replay){
    updateInterest();
    int now=elapsed++;
    int triggers=buttons&(Siege::L2|Siege::R2);
    int edge=triggers&~lastButtons;
    lastButtons=triggers;
    if(done)return false;
    if(age<0){
        bool near=motion.X>=532*64 && ab(motion.Z-112*64)<68*64;
        if(replay?now!=dialogueStart:!near)return false;
        pathLog("ENG_PATH begin=%d x=%d z=%d\n",now,motion.X,motion.Z);
    }
    ++age;
    if(route!=None){
        ++response;
        if(response>=203){
            done=true;
            pathLog("ENG_PATH return=%d route=%d lines=%u\n",now,int(route),seen);
            return false;
        }
    }else if(age>=prompt){
        if(!waiting){
            waiting=true;
            pathLog("ENG_PATH prompt=%d\n",now);
        }
        if(edge && triggers!=(Siege::L2|Siege::R2)){
            route=(edge&Siege::L2)?Combat:Training;
            response=0;
            waiting=false;
            pathLog("ENG_PATH selected=%d route=%d\n",now,int(route));
        }
    }
    // Let the last stride finish under the first line, as in the PC take.
    return age>=8;
}

int weight(){
    if(age<7 || done)return 0;
    int t=clamp((age-7)*256/59,0,256);
    if(response>20)t=clamp((72-response)*256/52,0,256);
    return t*t*(768-2*t)>>16;
}

int cameraYaw(){
    // Temporarily aim the view at Dom without feeding the pan back into the
    // analog heading. The simulation restores the original view after draw.
    int w=weight();
    if(!w)return motion.Yaw;
    // Offset the bearing by the lens shift, keeping Dom near frame centre
    // and the player's silhouette to the right of his face.
    int target=motion.Bearing(723*64-motion.X,105*64-motion.Z)+1520;
    int arc=((target-motion.Yaw+32768)&65535)-32768;
    return motion.Yaw+((arc*w)>>8);
}
int viewYaw(){
    int base=motion.InterestYaw(cameraYaw());
    return impact.yaw?(base+impact.yaw)&65535:base;
}

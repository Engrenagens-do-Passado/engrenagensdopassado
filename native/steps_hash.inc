// Hash each simulation tick independently of how many frames the port presents.
// Restore the player view after evaluating the directed camera.
unsigned hudHash=2166136261u;
void hashStep(unsigned& states,int& cameraYaw){
    int yaw=motion.Yaw, s=motion.ViewSin, c=motion.ViewCos;
    cameraYaw=path::viewYaw();
    motion.Yaw=cameraYaw;
    motion.ViewSin=motion.Wave(cameraYaw);
    motion.ViewCos=motion.Wave(cameraYaw+16384);
    yard::setup(true);
    motion.Yaw=yaw;
    motion.ViewSin=s;
    motion.ViewCos=c;
    const int fields[]={motion.X,motion.Z,yaw,motion.Pitch,motion.Facing,motion.Phase,
        motion.Weight,motion.AimWeight,motion.RoadieWeight,path::age,int(path::route),
        path::response,int(path::waiting),int(motion.Block),cameraYaw,
        yard::focusX,yard::focusZ,yard::pivot,yard::distance,yard::shoulder,
        yard::tiltSin,yard::tiltCos,yard::centre};
    for(int v:fields)states=(states^static_cast<uint32_t>(v))*16777619u;
    if(path::timeline.elapsed==1)hudHash=2166136261u;
    const auto view=Engrenagens::resolveHud(motion,path::timeline);
    using Hud=Engrenagens::CampaignHud;
    const int status[]={view.objective,view.notice,view.action,view.caption,view.light,
        int(view.choice),int(Hud::Reticle(motion.AimWeight,motion.ActionTicks)),
        int(Hud::ShowAmmo(motion.HudTicks)),Hud::Segments(motion.Gauge),motion.Rounds,
        int(motion.Shot),int(path::timeline.ChoiceSound()),path::timeline.CameraWeight()};
    for(int v:status)hudHash=(hudHash^static_cast<uint32_t>(v))*16777619u;
}

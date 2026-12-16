// One Maple mapping for the conformance probe and the textured campaign.
inline campaignReplay::Pad campaignPad(){
    using S=campaignReplay::Siege;
    const auto p=helengine::dreamcast::captureGamepad(0);
    if(!p.connected)return {};
    int buttons=p.buttons;
    if(buttons&S::Triangle)buttons|=S::R3;
    if(buttons&S::Circle)buttons|=S::Select;
    return {buttons,p.x/256,-p.y/255,((buttons>>13&1)-(buttons>>12&1))*96,
            ((buttons>>10&1)-(buttons>>11&1))*96};
}

// Used after Siege.cs and Walk.cs by the native ports and the host harness.
#pragma once
#define public
#define sealed
#define class struct
#define const static constexpr
#include "../codebase/CampaignInput.cs"
#include "../codebase/CampaignTimeline.cs"
#include "../codebase/CampaignHud.cs"
#undef const
#undef class
#undef sealed
#undef public
namespace Engrenagens {
inline int padActions(int buttons){
    return CampaignInput::Actions(buttons&Siege::X,buttons&Siege::Square,buttons&Siege::L1,
        buttons&Siege::L2,buttons&Siege::R2,buttons&Siege::R3,buttons&Siege::Select);
}
inline void applyActions(Walk& player,int lx,int ly,int rx,int ry,int keys){
    using A=CampaignInput;
    player.Tick(lx,ly,rx,ry,keys&A::Run,keys&A::WalkOnly,keys&A::Aim,keys&A::Fire,
        keys&A::Inspect,keys&A::Objectives,keys&A::Interact);
}
inline CampaignHud resolveHud(const Walk& player,CampaignTimeline& clock){
    CampaignHud view{};
    view.Update(clock.elapsed,clock.age,clock.waiting,clock.done,clock.Caption(),
        player.HallTicks,player.DoorTicks,player.Objectives,player.DoorTask,player.NearDoor,
        player.EventActive,player.LookTicks);
    return view;
}
}
#include "campaign_checks.inc"

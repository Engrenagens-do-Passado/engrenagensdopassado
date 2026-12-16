struct Row {
    const char* name;
    const char* hint;
};
constexpr Row mainRows[]={
    {"CAMPAIGN","PLAY STORY MODE"},
    {"VERSUS","MULTIPLAYER UNAVAILABLE"},
    {"ACHIEVEMENTS","VIEW SESSION PROGRESS"},
    {"OPTIONS","CHANGE YOUR SETTINGS"}
};
constexpr Row campaignRows[]={
    {"SINGLE PLAYER","PLAY ON YOUR OWN"},
    {"SPLIT SCREEN","UNAVAILABLE IN THIS BUILD"},
    {"JOIN COOP GAME","UNAVAILABLE IN THIS BUILD"},
    {"HOST COOP GAME","UNAVAILABLE IN THIS BUILD"}
};
constexpr Row singleRows[]={
    {"NEW GAME","START A NEW CAMPAIGN"},
    {"CONTINUE CAMPAIGN","NO SAVED CAMPAIGN"},
    {"LOAD PREVIOUS CHAPTER","NO SAVED CHAPTERS"}
};
constexpr Row difficultyRows[]={
    {"CASUAL","FOR OCCASIONAL PLAYERS"},
    {"HARDCORE","FOR EXPERIENCED PLAYERS"},
    {"INSANE","THE TOUGHEST CHALLENGE"}
};
constexpr Row awardRows[]={
    {"TAKE COVER","USE X NEAR A BARRIER"},
    {"PEEK","HOLD L2 WHILE IN COVER"},
    {"SWAP SHOULDER","PRESS R3 TO SWITCH SIDES"},
    {"SPRINT","MOVE FORWARD AND HOLD L3"}
};
constexpr Row optionRows[]={
    {"GAME SETTINGS","CHOOSE HINTS AND SHOULDER"},
    {"VIDEO SETTINGS","ADJUST MENU AND FPS DISPLAY"},
    {"AUDIO SETTINGS","ADJUST MUSIC AND EFFECTS"},
    {"VERSUS SETTINGS","MULTIPLAYER UNAVAILABLE"},
    {"CONTROL SETTINGS","TUNE THE ANALOG STICKS"},
    {"CREDITS","VIEW CREDITS"}
};
constexpr Row gameRows[]={
    {"SHOW HINTS","SHOW GAMEPLAY PROMPTS"},
    {"SHOULDER","STARTING CAMERA SIDE"},
    {"RESET ALL","RESTORE ALL DEFAULTS"}
};
constexpr Row videoRows[]={
    {"MENU LIGHT","ADJUST BACKGROUND LIGHT"},
    {"SHOW STATS","SHOW FPS RAM SPU AND VRAM"}
};
constexpr Row audioRows[]={
    {"EFFECTS","ADJUST EFFECTS VOLUME"},
    {"MENU SOUNDS","PLAY NAVIGATION SOUNDS"},
    {"MUSIC","ADJUST MENU MUSIC VOLUME"}
};
constexpr Row controlRows[]={
    {"SENSITIVITY","ADJUST CAMERA SPEED"},
    {"INVERT Y","REVERSE VERTICAL LOOK"},
    {"SWAP STICKS","EXCHANGE MOVE AND LOOK"},
#if defined(ENG_CAMPAIGN)
    {"VIBRATION","ENABLE CONTROLLER VIBRATION"},
#endif
};
struct Screen { const char* name; const Row* rows; int count; };
template<int N> constexpr Screen screen(const char* name,const Row (&rows)[N]) {
    return {name,rows,N};
}
constexpr Screen screens[]={
    {"",nullptr,0},screen("MAIN MENU",mainRows),screen("CAMPAIGN",campaignRows),
    screen("ACHIEVEMENTS",awardRows),screen("OPTIONS",optionRows),
    screen("GAME SETTINGS",gameRows),screen("VIDEO SETTINGS",videoRows),
    screen("AUDIO SETTINGS",audioRows),screen("CONTROL SETTINGS",controlRows),
    {"CREDITS",nullptr,0},{"",nullptr,0},screen("SINGLE PLAYER",singleRows),
    screen("SELECT DIFFICULTY",difficultyRows),{"LOADING",nullptr,0}
};
static_assert(sizeof(screens)/sizeof(screens[0])==Rules::Loading+1);

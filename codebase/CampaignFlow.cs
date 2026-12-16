namespace Engrenagens {
    // The device owns reads, DMA and fences. Ready means usable, including audio.
    public sealed class CampaignFlow {
        public const int Menu=0, Loading=1, Opening=2, Gameplay=3, Failed=4;
        public int stage, difficulty;
        public bool playReady;

        public bool SelectDifficulty(int choice) {
            if(stage!=Menu || choice<0 || choice>2) return false;
            difficulty=choice; stage=Loading;
            return true;
        }
        public bool OpeningReady() {
            if(stage!=Loading) return false;
            stage=Opening;
            return true;
        }
        public bool GameplayReady() {
            if(stage!=Opening || playReady) return false;
            playReady=true;
            return true;
        }
        public bool CanAdvance(int nextTick,int endTick) {
            return stage==Opening && nextTick>=0 && nextTick<=endTick &&
                (nextTick<endTick || playReady);
        }
        public bool GiveControl(int tick,int endTick) {
            if(!CanAdvance(tick,endTick) || tick!=endTick) return false;
            stage=Gameplay;
            return true;
        }
        public void Fail() { stage=Failed; }
    };
}

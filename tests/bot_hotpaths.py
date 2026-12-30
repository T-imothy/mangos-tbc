"""Exercise the compiled production helpers, comparing reward ordering with the old lookup."""
from pathlib import Path
import sys, tempfile, subprocess, re
core,bots=map(Path,sys.argv[1:3]); era=sys.argv[3]
def load(p):return p.read_text(encoding='utf-8-sig')
def part(s,start,end):
    i=s.index(start)
    return s[i:s.index(end,i)]
c=load(bots/'playerbot/RandomItemMgr.cpp')
h=load(bots/'playerbot/RandomItemMgr.h')
m=load(core/'src/game/Maps/Map.cpp')
mh=load(core/'src/game/Maps/Map.h')
taxi=part(load(bots/'playerbot/strategy/actions/RpgSubActions.cpp'),'bool RpgTaxiAction::Execute','bool activated = bot->ActivateTaxiPathTo')
assert taxi.index('bot->IsInCombat()')<taxi.index('ai->Unmount()')
assert 'm_botTurns.erase(player->GetGUIDLow())' in m and 'HasUrgentCommand()' in m
assert m.index('HasRealPlayerMaster()',m.index('bool const budgetIdle')) < m.index('turn->AdvanceCore')
assert 'if (!shouldUpdateBot && fairTurns && gap >= 2u * baseCadence)' in m
assert 'm_weightScales[id].byStat.emplace(stat.stat, stat.weight)' in c
assert 'if (!results) results = nativeRows()' in c and 'equipCache.clear();' in c
recovery=''
if era=='ONE':
    s=load(core/'src/game/DBScripts/ScriptMgr.cpp')
    policy=part(s,'enum class PartnerRecovery','\n}\n')
    assert 'return endSequence;' in s and 'AI_EVENT_CUSTOM_EVENTAI_B' in s and 'SCRIPT_TYPE_RELAY, 18039' in s
    recovery=r'''
    enum {SCRIPT_FLAG_BUDDY_AS_TARGET=1,SCRIPT_TYPE_RELAY=9,SCRIPT_TYPE_CREATURE_MOVEMENT=8,SCRIPT_COMMAND_DESPAWN_SELF=18,SCRIPT_COMMAND_MOVE_DYNAMIC=37,SCRIPT_COMMAND_STAND_STATE=28,SCRIPT_COMMAND_EMOTE=1,SCRIPT_COMMAND_SET_FACING=36,SCRIPT_COMMAND_SET_ACTIVEOBJECT=21,SCRIPT_COMMAND_PAUSE_WAYPOINTS=32};
''' +policy+r'''
    void TestPartners(){
        using R=PartnerRecovery;
        for (auto id : {2145301,2145302}) {
            assert(ExpiredWorkerCast(8,id,21453,21455,20,37067,1));
            assert(!ExpiredWorkerCast(8,id,21453,21455,20,37068,1));
            assert(!ExpiredWorkerCast(8,id,21453,21455,30,37067,1));
            assert(!ExpiredWorkerCast(9,id,21453,21455,20,37067,1));
            assert(!ExpiredWorkerCast(8,id,21455,21453,20,37067,1));
        }
        for(auto id : {19453,19635})
        {
            for(auto cmd:{1,28,36}) assert(MissingPartner(9,18021,cmd,id,18853,20)==R::Patrol);
            assert(MissingPartner(9,18020,37,id,18853,20)==R::Patrol);
        }
        for (auto cmd : {21,32,37}) assert(MissingPartner(9,18028,cmd,18855,19643,20)==R::Magister);
        assert(MissingPartner(9,18028,37,18855,19643,10)==R::Unexpected);
        assert(MissingPartner(9,18028,37,19643,18855,20)==R::Unexpected);
        assert(MissingPartner(9,18029,37,18855,19643,20)==R::Unexpected);
        assert(MissingPartner(9,18040,37,19779,19439,10)==R::Geologist);
        assert(MissingPartner(9,18037,37,18852,19483,20)==R::Engineer);
        assert(MissingPartner(9,18035,37,18857,19483,20)==R::Engineer);
        assert(MissingPartner(8,2105101,18,21051,21025,10)==R::AlreadyGone);
        assert(MissingPartner(8,18040,37,19779,19439,10)==R::Unexpected);
        assert(MissingPartner(9,18040,37,19779,19439,20)==R::Unexpected);
        assert(MissingPartner(9,18021,36,19453,1,20)==R::Unexpected);
        assert(MissingPartner(9,18037,37,1,19483,20)==R::Unexpected);
    }
'''
code=r'''
#include <array>
#include <algorithm>
#include <list>
#include <vector>
#include <map>
#include <memory>
#include <cassert>
#include <string>
#include <chrono>
#include <unordered_map>
#include <charconv>
#include <iostream>
using uint32=uint32_t;
using uint8=uint8_t;
#define MAX_STAT_SCALES 32
enum ItemSpecType{ITEM_SPEC_NONE};
@ITEM@
struct Quest{
    uint32 id,RewItemId[4]{},RewChoiceItemId[6]{};
    uint32 GetQuestId()const{return id;}
    uint32 GetRewItemsCount()const{return 4;}
    uint32 GetRewChoiceItemsCount()const{return 6;}
};
struct ObjectMgr {
    using QuestMap=std::map<uint32,std::unique_ptr<Quest>>;
    QuestMap quests;
    QuestMap const& GetQuestTemplates(){return quests;}
} sObjectMgr;
struct Config{bool enabled=true;bool GetBoolDefault(char const*,bool){return enabled;}}sConfig;
struct Log{void outError(char const*,...){++errors;}void outPerformance(char const*,...){} void outDetail(char const*,...){} int errors=0;}sLog;
struct Field{uint32 v=0;const char* GetString(){return "ok";}uint32 GetUInt32(){return v;}};
struct Result{Field fields[41];Field* Fetch(){return fields;}uint32 GetRowCount(){return 1;} bool NextRow(){return false;}};
struct Database{
    std::vector<std::string> writes; bool fail=false;
    bool DirectExecute(char const* data){writes.emplace_back(data);return !fail;}
    std::unique_ptr<Result> Query(char const*){auto r=std::make_unique<Result>();r->fields[0].v=27;return r;}
} CharacterDatabase;
@CACHES@
@PARSE@
@REWARDS@
@TURN@
@RECOVERY@
int main(){
    @TESTRECOVERY@
    @SPACING@
    uint32 pressure=0,extra=0;
    UpdateIdleSpacing(1000,20,16,pressure,extra);
    assert(extra==0);
    for(int n=0;n<700;++n) UpdateIdleSpacing(30,20,16,pressure,extra);
    assert(extra==8);
    for(int n=0;n<700;++n) UpdateIdleSpacing(5,20,16,pressure,extra);
    assert(extra==0);
    BotTurn turn(125);
    uint32 diff=0;
    for(int i=1;i<=3;i++)assert(!turn.AdvanceCore(100,4,true,diff));
    assert(turn.AdvanceCore(109,4,true,diff)&&diff==409);
    assert(!turn.AdvanceCore(60,4,true,diff));
    assert(turn.AdvanceCore(80,4,false,diff)&&diff==140);
    assert(turn.AdvanceCore(101,1,true,diff)&&diff==101);
    for(unsigned i=1;i<=6000;i++){
        auto q=std::make_unique<Quest>();
        q->id=i;
        q->RewItemId[0]=i%500;
        q->RewItemId[2]=i%500;
        q->RewItemId[3]=i%477;
        q->RewChoiceItemId[1]=i%500;
        q->RewChoiceItemId[5]=i%101;
        sObjectMgr.quests[i]=std::move(q);
    }
    auto t0=std::chrono::steady_clock::now();
    auto rewards=IndexRewards();
    auto t1=std::chrono::steady_clock::now();
    assert(!rewards.count(0));
    for(int i=1;i<=512;i++)assert(rewards[i]==GetQuestIdsForItem(i));
    auto t2=std::chrono::steady_clock::now();
    auto us=[](auto d){return std::chrono::duration_cast<std::chrono::microseconds>(d).count();};
    std::cout<<"index_us="<<us(t1-t0)<<" compare_with_scans_us="<<us(t2-t1)<<"\n";
    std::array<uint32,6> a{};
    assert(ParseEquipment("5,31,80,10,4,4294967295",a)&&a[0]==5&&a[5]==UINT32_MAX);
    for(char const* bad:{"","3,1,1,1,2","3,2,1,,1,9","3,2,1,1,7,9,1","1,-1,4,5,6,7","1,2,3,4,5,4294967296"})assert(!ParseEquipment(bad,a));
    ItemInfoEntry item;item.itemId=27;
    ItemProjectionWriter sync;sync.Save(item); sync.Finish();
    assert(CharacterDatabase.writes.empty());
    item.weights[32]=UINT32_MAX;
    assert(item.Weight(33)==0 && item.Weight(32)==UINT32_MAX);
    assert(ProjectItem(item)[40]==UINT32_MAX);
    sync.Save(item);sync.Finish();
    assert(CharacterDatabase.writes.size()==1&&CharacterDatabase.writes.back().ends_with(",4294967295)"));
    CharacterDatabase.writes.clear();
    for(uint32 i=0;i<257;i++){item.itemId=i;sync.Save(item);}
    sync.Finish();assert(CharacterDatabase.writes.size()==3);
    CharacterDatabase.fail=true;sync.Save(item);sync.Finish();assert(sLog.errors==1);
}
'''
for k,v in dict(ITEM=part(h,'struct ItemInfoEntry','typedef std::vector<WeightScaleStat>'),CACHES=part(c,'    using RewardIndex','\n}\n'),PARSE=part(c,'static bool ParseEquipment','void RandomItemMgr::BuildEquipCache'),REWARDS=part(c,'std::vector<uint32> RandomItemMgr::GetQuestIdsForItem','\n}') .replace('RandomItemMgr::','')+'\n}',TURN=part(mh,'struct BotTurn','std::unordered_map<uint32, BotTurn>'),SPACING=part(m,'auto UpdateIdleSpacing','    static const bool adaptiveTurns'),RECOVERY=recovery,TESTRECOVERY='TestPartners();' if recovery else '').items():
    code=code.replace('@'+k+'@',v)
with tempfile.TemporaryDirectory() as temp:
    p=Path(temp)
    (p/'hot.cpp').write_text(code)
    subprocess.run(['cl','/nologo','/EHsc','/std:c++20','/O2','/Fe:hot.exe','hot.cpp'],cwd=p,check=True)
    subprocess.run([str(p/'hot.exe')],cwd=p,timeout=25,check=True)
print(era,'hot paths passed')

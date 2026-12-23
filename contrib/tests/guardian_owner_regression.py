"""Run the production TBC guardian summon with a trap caster and no unit caster."""
from pathlib import Path
import subprocess
import tempfile
from movement_height_regression import block

src = Path(__file__).resolve().parents[2] / "src/game"
effects = (src / "Spells/SpellEffects.cpp").read_text()
guardian = block(effects, "bool Spell::DoSummonGuardian(")
owner = block((src / "Entities/GameObject.cpp").read_text(), "Unit* GameObject::GetOwner() const")

code = r"""
#include <cassert>
#include <vector>
using uint32=unsigned;
using SpellEffectIndex=int;
#define MANGOS_ASSERT assert
enum {TYPEID_PLAYER, HIGHGUID_PET, PET_SAVE_AS_DELETED, UNIT_FIELD_FLAGS,
 UNIT_NPC_FLAGS, UNIT_FIELD_PET_NAME_TIMESTAMP, UNIT_CREATED_BY_SPELL,
 UNIT_FLAG_PLAYER_CONTROLLED, UNIT_FIELD_BYTES_2, UNIT_BYTES_2_OFFSET_DEBUFF_LIMIT,
 UNIT_BYTE2_PLAYER_CONTROLLED_DEBUFF_LIMIT, UNIT_BYTE2_CREATURE_DEBUFF_LIMIT};
enum PetType { GUARDIAN_PET };
struct Pet;
struct Unit;
struct Map {
 Unit* owner=nullptr;
 Unit* GetUnit(unsigned) {return owner;}
 unsigned GenerateLocalLowGuid(int,unsigned id) {return id;}
};
struct WorldObject {
 Map* map;
 bool world=true,go=false;
 bool IsInWorld()const{return world;}
 bool IsGameObject()const{return go;}
 Map* GetMap()const{assert(world&&map);return map;}
};
struct GameObject : WorldObject {
 unsigned GetOwnerGuid()const{return 51;}
 Unit* GetOwner() const;
};
__GET_OWNER__
struct Unit : WorldObject {
 unsigned added=0;
 unsigned GetObjectGuid()const{return 51;}
 float GetOrientation()const{return 1.f;}
 int GetTypeId()const{return TYPEID_PLAYER;}
 unsigned GetFaction()const{return 33;}
 bool HasFlag(int,int)const{return true;}
 bool IsImmuneToNPC()const{return false;}
 bool IsImmuneToPlayer()const{return false;}
 bool IsPvP()const{return true;}
 Pet* FindGuardianWithEntry(unsigned){return nullptr;}
 void AddGuardian(Pet*){++added;}
};
struct CreatureCreatePos{
 CreatureCreatePos(Map* map,float,float,float,float angle){assert(map&&angle==-1.f);}
};
struct CreatureInfo {unsigned UnitFlags=0,NpcFlags=0,SpellList=0;};
struct ObjectMgr {
 unsigned allocated=0;
 unsigned GeneratePetNumber(){return ++allocated;}
 static CreatureInfo const* GetCreatureTemplate(unsigned){static CreatureInfo c;return &c;}
} sObjectMgr;
struct Log {void outErrorDb(const char*,unsigned,unsigned){} void outError(const char*,unsigned,unsigned){}} sLog;
struct CharmInfo {void SetPetNumber(unsigned,bool){}};
struct Pet {
 unsigned guid=0,faction=0,level=0;
 bool pvp=false;
 Pet(PetType){}
 void Unsummon(int,Unit*){}
 bool Create(unsigned,CreatureCreatePos&,CreatureInfo const*,unsigned){return true;}
 void SetLoading(bool){}
 void SetRespawnCoord(CreatureCreatePos&){}
 void SetDuration(int){}
 CreatureInfo const* GetCreatureInfo(){return ObjectMgr::GetCreatureTemplate(0);}
 void SetOwnerGuid(unsigned g){guid=g;}
 void SetUInt32Value(int,unsigned){}
 void setFaction(unsigned f){faction=f;}
 void SetCanModifyStats(bool){}
 void InitStatsForLevel(unsigned l){level=l;}
 void SetFlag(int,int){}
 void SetByteValue(int,int,int){}
 void SetImmuneToNPC(bool){}
 void SetImmuneToPlayer(bool){}
 void SetPvP(bool b){pvp=b;}
 CharmInfo* GetCharmInfo(){return nullptr;}
 void SetSpellList(unsigned){}
};
struct CreaturePosition{float x=1,y=2,z=3;Pet* creature=nullptr;};
using CreatureSummonPositions=std::vector<CreaturePosition>;
struct SummonPropertiesEntry{};
struct SpellEntry{unsigned Id=34600,EffectMiscValue[2]={19921,19833},DurationIndex=1,Category=1;};
struct Spell{
 Unit* m_caster=nullptr;
 WorldObject* m_trueCaster=nullptr;
 bool m_IsTriggeredSpell=true;
 SpellEntry* m_spellInfo;
 int m_duration=15;
 bool DoSummonGuardian(CreatureSummonPositions&,SummonPropertiesEntry const*,SpellEffectIndex,uint32);
};
__GUARDIAN__
int main(){
 SpellEntry info;
 SummonPropertiesEntry prop;
 Map map,other;
 Unit hunter{};
 hunter.map=&map;
 GameObject trap{};
 trap.map=&map;trap.go=true;
 Spell spell{nullptr,&trap,true,&info};
 auto run=[&](bool expected,int effect){
   CreatureSummonPositions list(3);
   auto before=sObjectMgr.allocated;
   auto added=hunter.added;
   assert(spell.DoSummonGuardian(list,&prop,effect,70)==expected);
   assert(sObjectMgr.allocated-before==(expected?3u:0u));
   assert(hunter.added-added==(expected?3u:0u));
   for(auto& pos:list){
     Pet* p=pos.creature;
     if(!expected){assert(!p);continue;}
     assert(p&&p->guid==hunter.GetObjectGuid()&&p->faction==hunter.GetFaction()&&p->pvp&&p->level==70);
     delete p;
   }
 };
 run(false,0);
 map.owner=&hunter;
 run(true,0);run(true,1);
 hunter.world=false;run(false,0);hunter.world=true;
 hunter.map=&other;run(false,0);hunter.map=&map;
 trap.world=false;run(false,0);trap.world=true;
 spell.m_trueCaster=nullptr;run(false,0);
 spell.m_trueCaster=&hunter;run(false,0);
 spell.m_caster=&hunter;spell.m_IsTriggeredSpell=false;run(true,0);
}
"""
with tempfile.TemporaryDirectory(prefix="guardian-owner-") as tmp:
    f = Path(tmp) / "guardian.cpp"
    f.write_text(code.replace("__GET_OWNER__", owner).replace("__GUARDIAN__", guardian))
    subprocess.run(["cl", "/nologo", "/std:c++20", "/EHsc", "/Od", "/UNDEBUG", f.name],
                   cwd=tmp, check=True)
    subprocess.run([str(f.with_suffix(".exe"))], cwd=tmp, timeout=10, check=True)

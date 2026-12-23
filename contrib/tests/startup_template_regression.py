"""Exercise the production template validation against valid and invalid inputs."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
from movement_height_regression import block
src = (root / 'src/game/MotionGenerators/WaypointManager.cpp').read_text()
assert 'if (!cData->id && HasRandomWaypointOwner(itr))' in src
code = r"""
#include <cassert>
#include <map>
#include <vector>
using uint32 = unsigned;
enum { TYPEID_UNIT=3 };
struct Candidate { unsigned Entry; };
struct Group { std::vector<Candidate> RandomEntries; };
struct Groups { std::map<std::pair<uint32,uint32>,Group*> spawnGroupByGuidMap; };
struct ObjectMgr {
    Groups* data=nullptr;
    Groups* GetSpawnGroupContainer() { return data; }
    static bool GetCreatureTemplate(unsigned id) { return id==17819 || id==17820; }
} sObjectMgr;
""" + block(src, 'static bool HasRandomWaypointOwner(') + r"""
int main(){
    assert(!HasRandomWaypointOwner(5600395));
    Groups groups;
    sObjectMgr.data=&groups;
    Group group;
    groups.spawnGroupByGuidMap[{5600395,5}]=&group;
    assert(!HasRandomWaypointOwner(5600395));
    groups.spawnGroupByGuidMap[{5600395,TYPEID_UNIT}]=&group;
    assert(!HasRandomWaypointOwner(5600395));
    group.RandomEntries={{17819},{17820}};
    assert(HasRandomWaypointOwner(5600395));
    assert(!HasRandomWaypointOwner(5600396));
    group.RandomEntries.push_back({999});
    assert(!HasRandomWaypointOwner(5600395));
    group.RandomEntries={{0}};
    assert(!HasRandomWaypointOwner(5600395));
}
"""

with tempfile.TemporaryDirectory(prefix="template-check-") as tmp:
    path = Path(tmp) / 'check.cpp'
    path.write_text(code)
    subprocess.run(['cl','/nologo','/std:c++20','/EHsc','/UNDEBUG',path.name],cwd=tmp,check=True)
    subprocess.run([str(path.with_suffix('.exe'))],cwd=tmp,timeout=10,check=True)

add_executable(arch4_memory_tests memory_tests.cpp)
target_compile_features(arch4_memory_tests PRIVATE cxx_std_20)
target_include_directories(arch4_memory_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
add_test(NAME arch4_memory COMMAND arch4_memory_tests)

add_executable(arch4_event_tests event_tests.cpp)
target_link_libraries(arch4_event_tests PRIVATE game shared g3dlite Detour)
add_test(NAME arch4_events COMMAND arch4_event_tests)
add_executable(arch4_socket_tests socket_tests.cpp)
target_compile_features(arch4_socket_tests PRIVATE cxx_std_20)
target_link_libraries(arch4_socket_tests PRIVATE shared)
if(WIN32)
  target_link_libraries(arch4_socket_tests PRIVATE ws2_32)
endif()
add_test(NAME arch4_socket COMMAND arch4_socket_tests)
foreach(arch4_test arch4_memory_tests arch4_event_tests arch4_socket_tests)
  target_link_libraries(${arch4_test} PRIVATE cmangos-compile-option-interface)
endforeach()
if(TARGET arch4_navigation_tests)
  target_link_libraries(arch4_navigation_tests PRIVATE cmangos-compile-option-interface)
endif()

add_executable(arch4_shuffle_tests shuffle_tests.cpp)
target_compile_features(arch4_shuffle_tests PRIVATE cxx_std_20)
target_include_directories(arch4_shuffle_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
target_link_libraries(arch4_shuffle_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_shuffle COMMAND arch4_shuffle_tests)

add_executable(arch4_account_tests account_membership_tests.cpp)
target_compile_features(arch4_account_tests PRIVATE cxx_std_20)
target_include_directories(arch4_account_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
target_link_libraries(arch4_account_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_accounts COMMAND arch4_account_tests)

if(BUILD_PLAYERBOTS)
include(FetchContent)
FetchContent_GetProperties(PlayerBots SOURCE_DIR _arch4_playerbots_source)
add_executable(arch4_name_tests ${_arch4_playerbots_source}/tests/named_context_lookup_native.cpp)
target_compile_features(arch4_name_tests PRIVATE cxx_std_20)
target_include_directories(arch4_name_tests PRIVATE ${_arch4_playerbots_source}/playerbot/strategy)
target_link_libraries(arch4_name_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_names COMMAND arch4_name_tests)
endif()

if(BUILD_PLAYERBOTS)
add_executable(arch4_chat_queue_tests chat_queue_tests.cpp)
target_compile_features(arch4_chat_queue_tests PRIVATE cxx_std_20)
target_include_directories(arch4_chat_queue_tests PRIVATE ${CMAKE_BINARY_DIR}/playerbot_lifecycle)
target_link_libraries(arch4_chat_queue_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_chat_queue COMMAND arch4_chat_queue_tests)
set_tests_properties(arch4_chat_queue PROPERTIES TIMEOUT 10)
endif()

add_executable(arch4_storage_tests storage_tests.cpp)
target_compile_features(arch4_storage_tests PRIVATE cxx_std_20)
target_include_directories(arch4_storage_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
target_link_libraries(arch4_storage_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_storage COMMAND arch4_storage_tests)

add_executable(arch4_resource_tests resource_tests.cpp)
target_link_libraries(arch4_resource_tests PRIVATE game shared g3dlite Detour cmangos-compile-option-interface)
add_test(NAME arch4_resources COMMAND arch4_resource_tests)
set_tests_properties(arch4_resources PROPERTIES WORKING_DIRECTORY "$<TARGET_FILE_DIR:mangosd>" TIMEOUT 60)

if(WIN32 AND MANTECH_PROFILE_ALLOCATIONS)
  add_executable(arch4_profile_tests profile_tests.cpp ${PROJECT_SOURCE_DIR}/src/mangosd/AllocationProfile.cpp)
  target_include_directories(arch4_profile_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
  target_link_libraries(arch4_profile_tests PRIVATE dbghelp cmangos-compile-option-interface)
  file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/profile-fixture")
  add_test(NAME arch4_profile COMMAND arch4_profile_tests)
  set_tests_properties(arch4_profile PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/profile-fixture" TIMEOUT 60)
endif()

if(WIN32 AND MANTECH_DEV_DIAGNOSTICS)
  add_executable(arch4_diagnostics_tests diagnostics_tests.cpp)
  target_include_directories(arch4_diagnostics_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
  target_link_libraries(arch4_diagnostics_tests PRIVATE psapi cmangos-compile-option-interface)
  file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/diagnostic-fixture")
  add_test(NAME arch4_diagnostics COMMAND arch4_diagnostics_tests)
  set_tests_properties(arch4_diagnostics PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/diagnostic-fixture")
endif()

# Compile the actual scalar aura-read functions with a small container fixture.
file(READ "${PROJECT_SOURCE_DIR}/src/game/Entities/Unit.cpp" _aura_unit)
string(FIND "${_aura_unit}" "int32 Unit::GetTotalAuraModifier(AuraType auratype) const" _aura_start)
string(FIND "${_aura_unit}" "bool Unit::AddSpellAuraHolder(" _aura_end)
math(EXPR _aura_length "${_aura_end}-${_aura_start}")
string(SUBSTRING "${_aura_unit}" ${_aura_start} ${_aura_length} _aura_functions)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/aura_read_functions.inc" "${_aura_functions}")
string(REGEX MATCHALL "(int32|float) Unit::[^\n]+" _aura_signatures "${_aura_functions}")
set(_aura_declarations "")
foreach(_aura_signature IN LISTS _aura_signatures)
  string(REPLACE "Unit::" "" _aura_signature "${_aura_signature}")
  string(APPEND _aura_declarations "${_aura_signature};\n")
endforeach()
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/aura_read_declarations.inc" "${_aura_declarations}")
add_executable(arch4_aura_read_tests aura_read_tests.cpp)
target_compile_features(arch4_aura_read_tests PRIVATE cxx_std_20)
target_include_directories(arch4_aura_read_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared ${CMAKE_CURRENT_BINARY_DIR})
target_link_libraries(arch4_aura_read_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_aura_reads COMMAND arch4_aura_read_tests)
if(BUILD_PLAYERBOTS)
  add_executable(arch4_link_read_tests link_read_tests.cpp)
  target_compile_features(arch4_link_read_tests PRIVATE cxx_std_20)
  target_include_directories(arch4_link_read_tests PRIVATE ${CMAKE_BINARY_DIR}/playerbot_hotpaths)
  target_link_libraries(arch4_link_read_tests PRIVATE cmangos-compile-option-interface)
  add_test(NAME arch4_link_reads COMMAND arch4_link_read_tests)
endif()

add_executable(arch4_map_order_tests map_order_tests.cpp)
target_compile_features(arch4_map_order_tests PRIVATE cxx_std_20)
target_include_directories(arch4_map_order_tests PRIVATE ${PROJECT_SOURCE_DIR}/src/shared)
target_link_libraries(arch4_map_order_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_map_order COMMAND arch4_map_order_tests)

if(BUILD_PLAYERBOTS)
  get_target_property(playerbots_SOURCE_DIR playerbots SOURCE_DIR)
  include("${playerbots_SOURCE_DIR}/tests/chat/CMakeLists.txt")
endif()

find_package(Python3 REQUIRED COMPONENTS Interpreter)
add_test(NAME ground_path_endpoint COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/ground_path_regression.py ${PROJECT_SOURCE_DIR})
add_test(NAME core_hound_reignite COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/core_hound_reignite_regression.py ${PROJECT_SOURCE_DIR})
add_test(NAME guardian_owner COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/contrib/tests/guardian_owner_regression.py)
add_test(NAME startup_template_validation COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/contrib/tests/startup_template_regression.py)
add_test(NAME retention_visibility COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/contrib/tests/visibility_retention_regression.py)
if(BUILD_PLAYERBOTS)
  add_test(NAME travel_shutdown COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/travel_shutdown_regression.py ONE)
  add_test(NAME retention_travel COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/travel_route_recovery_regression.py)
  add_test(NAME retention_flee COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/flee_distance_recovery_regression.py)
endif()

# Exercise the production string-ID branch with bounded world-object fixtures.
file(READ "${PROJECT_SOURCE_DIR}/src/game/DBScripts/ScriptMgr.cpp" _buddy_source)
string(FIND "${_buddy_source}" "else if (m_script->data_flags & SCRIPT_FLAG_BUDDY_BY_STRING_ID)" _buddy_start)
string(FIND "${_buddy_source}" "else                                                // Buddy by entry" _buddy_end)
math(EXPR _buddy_length "${_buddy_end} - ${_buddy_start}")
string(SUBSTRING "${_buddy_source}" ${_buddy_start} ${_buddy_length} _buddy_branch)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/script_string_buddy.inc" "${_buddy_branch}")
add_executable(arch4_script_buddy_tests script_buddy_tests.cpp)
target_include_directories(arch4_script_buddy_tests PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
target_link_libraries(arch4_script_buddy_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_script_buddy COMMAND arch4_script_buddy_tests)

file(READ "${PROJECT_SOURCE_DIR}/src/game/Entities/GameObject.cpp" _solo_source)
string(FIND "${_solo_source}" "bool GameObject::CanCompleteSoloRitual() const" _solo_start)
string(FIND "${_solo_source}" "void GameObject::TriggerSummoningRitual()" _solo_end)
math(EXPR _solo_length "${_solo_end} - ${_solo_start}")
string(SUBSTRING "${_solo_source}" ${_solo_start} ${_solo_length} _solo_function)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/solo_ritual_function.inc" "${_solo_function}")
add_executable(arch4_solo_ritual_tests solo_ritual_tests.cpp)
target_include_directories(arch4_solo_ritual_tests PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
target_link_libraries(arch4_solo_ritual_tests PRIVATE cmangos-compile-option-interface)
add_test(NAME arch4_solo_ritual COMMAND arch4_solo_ritual_tests)

string(FIND "${_solo_source}" "    // A one-participant owned ritual is already full" _schedule_start)
string(FIND "${_solo_source}" "    if (m_delayedActionTimer)
    {
        if (m_delayedActionTimer <= diff)" _schedule_end)
math(EXPR _schedule_length "${_schedule_end} - ${_schedule_start}")
string(SUBSTRING "${_solo_source}" ${_schedule_start} ${_schedule_length} _schedule_code)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/solo_ritual_schedule.inc" "${_schedule_code}")

if(WIN32 AND MSVC)
  add_executable(fatal_exit_probe fatal_exit_probe.cpp ${PROJECT_SOURCE_DIR}/src/shared/Platform/WheatyExceptionReport.cpp)
  target_link_libraries(fatal_exit_probe PRIVATE shared dbghelp)
  add_test(NAME fatal_exit_capture COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/fatal_exit_regression.py $<TARGET_FILE:fatal_exit_probe>)
  set_tests_properties(fatal_exit_capture PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME mc_garr_combat COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/garr_combat_regression.py)
  add_test(NAME mc_support_combat COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/molten_core_support_regression.py)
  add_test(NAME raid_pack_combat COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/raid_pack_combat_regression.py)
  set_tests_properties(mc_garr_combat mc_support_combat raid_pack_combat PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC)
  add_test(NAME eternal_item_cooldown_override COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/item_cooldown_override_regression.py ${PROJECT_SOURCE_DIR})
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME priest_power_infusion COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/priest_power_infusion_regression.py)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME mc_trash_priority COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/mc_trash_priority_regression.py)
  add_test(NAME encounter_damage_shield COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/encounter_damage_pause_regression.py)
endif()

add_test(NAME ragnaros_phase COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/ragnaros_phase_regression.py ${CMAKE_SOURCE_DIR})
add_test(NAME ragnaros_root COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/ragnaros_root_regression.py ${CMAKE_SOURCE_DIR})

add_test(NAME event_abort_lifetime COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/event_abort_lifetime_regression.py ${CMAKE_SOURCE_DIR})

add_test(NAME corpse_team_condition COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/corpse_team_condition_regression.py ${CMAKE_SOURCE_DIR})

add_test(NAME native_spell_start_lifetime COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/spell_start_lifetime_regression.py ${CMAKE_SOURCE_DIR})

add_test(NAME eventai_ranged_metadata COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/eventai_ranged_metadata_regression.py ${CMAKE_SOURCE_DIR})

add_test(NAME portable_mailbox_faction COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/portable_mailbox_faction_regression.py ${CMAKE_SOURCE_DIR})
add_test(NAME socket_header_rejection COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/socket_header_rejection_regression.py ${CMAKE_SOURCE_DIR})
if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME urgent_attack COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/urgent_attack_regression.py)
  add_test(NAME raid_entry_roster COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/recruitment_regression.py ${_arch4_playerbots_source})
  add_test(NAME rpg_taxi_failure COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/rpg_taxi_failure_regression.py)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME explicit_attack_wait COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/explicit_attack_wait_regression.py)
  add_test(NAME mc_pack_engagement COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/mc_pack_engagement_regression.py)
endif()
if(WIN32 AND MSVC)
  add_test(NAME transmog_equipment COMMAND ${Python3_EXECUTABLE} ${CMAKE_SOURCE_DIR}/tests/transmog_equipment_regression.py ${CMAKE_SOURCE_DIR})
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME party_pull_wakeup COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/party_pull_wakeup_regression.py)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME generic_raid_flee COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/generic_raid_flee_regression.py)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME mc_position_handoff COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/mc_position_handoff_regression.py)
  add_test(NAME raid_maintenance_combat COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/raid_maintenance_combat_regression.py)
  add_test(NAME mc_native_hazards COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/molten_core_position_regression.py)
  set_tests_properties(mc_position_handoff raid_maintenance_combat mc_native_hazards PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME upstream_sync COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/upstream_sync_regression.py)
  set_tests_properties(upstream_sync PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME lava_trash_control COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/lava_trash_control_regression.py)
  set_tests_properties(lava_trash_control PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME mc_loose_trash COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/mc_loose_trash_regression.py)
  set_tests_properties(mc_loose_trash PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME raid_regroup COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/raid_regroup_regression.py)
  set_tests_properties(raid_regroup PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME convenience_summon COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/convenience_summon_regression.py)
  add_test(NAME raid_summon_binding COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/raid_summon_binding_regression.py)
  set_tests_properties(convenience_summon raid_summon_binding PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME shared_engagement_sequence COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/shared_engagement_sequence_regression.py)
  add_test(NAME controlled_companion_scheduler COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/controlled_companion_scheduler_regression.py)
  set_tests_properties(shared_engagement_sequence controlled_companion_scheduler PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME mc_rotation_recovery COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/mc_rotation_recovery_regression.py)
  set_tests_properties(mc_rotation_recovery PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME movement_failure_readiness COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/movement_failure_readiness_regression.py)
  set_tests_properties(movement_failure_readiness PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME alterac_engagement COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/alterac_engagement_regression.py)
  set_tests_properties(alterac_engagement PROPERTIES TIMEOUT 120)
  add_test(NAME alterac_objectives COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/alterac_objective_regression.py --core ${PROJECT_SOURCE_DIR} --era ONE)
  set_tests_properties(alterac_objectives PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME encounter_arrival COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/encounter_arrival_regression.py)
  set_tests_properties(encounter_arrival PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME debuff_admission COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/debuff_admission_regression.py)
  set_tests_properties(debuff_admission PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME group_buff_coordination COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/group_buff_coordination_regression.py)
  set_tests_properties(group_buff_coordination PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME firewalker_healing COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/firewalker_healing_regression.py)
  set_tests_properties(firewalker_healing PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME forced_movement_recovery COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/forced_movement_recovery_regression.py)
  set_tests_properties(forced_movement_recovery PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME healing_selection COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/healing_selection_regression.py)
  set_tests_properties(healing_selection PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME full_health_wound COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/full_health_wound_regression.py)
  set_tests_properties(full_health_wound PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME heal_interrupt_recheck COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/heal_interrupt_recheck_regression.py)
  set_tests_properties(heal_interrupt_recheck PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME cross_healer COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/cross_healer_regression.py)
  set_tests_properties(cross_healer PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME healing_window COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/healing_window_regression.py)
  set_tests_properties(healing_window PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC)
  add_test(NAME geddon_patrol COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/geddon_patrol_regression.py ${PROJECT_SOURCE_DIR})
  set_tests_properties(geddon_patrol PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME battleground_objective_recovery COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/classic_bg_recovery_regression.py)
  set_tests_properties(battleground_objective_recovery PROPERTIES TIMEOUT 180)
  add_test(NAME battleground_liveness COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/battleground_liveness_regression.py)
  set_tests_properties(battleground_liveness PROPERTIES TIMEOUT 180)
  add_test(NAME pvp_warsong COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/pvp_warsong_regression.py)
  set_tests_properties(pvp_warsong PROPERTIES TIMEOUT 180)
  add_test(NAME pvp_control COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/pvp_control_regression.py)
  set_tests_properties(pvp_control PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME bot_preparation_target COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/bot_preparation_target_regression.py)
  set_tests_properties(bot_preparation_target PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_MODULE_DUALSPEC)
  add_test(NAME dualspec_lifecycle COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/dualspec_lifecycle_regression.py ${PROJECT_SOURCE_DIR})
  add_test(NAME dualspec_action_mirror COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/test_dualspec_action_mirror.py)
  set_tests_properties(dualspec_lifecycle dualspec_action_mirror PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC)
  add_test(NAME seasonal_condition COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/seasonal_condition_regression.py ${PROJECT_SOURCE_DIR})
  set_tests_properties(seasonal_condition PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME logout_save COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/logout_save_regression.py ${_arch4_playerbots_source})
  set_tests_properties(logout_save PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC)
  add_test(NAME instance_pack_integrity COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/instance_pack_regression.py ${PROJECT_SOURCE_DIR})
  set_tests_properties(instance_pack_integrity PROPERTIES TIMEOUT 120)
endif()

if(WIN32 AND MSVC)
  add_test(NAME delayed_script_guard COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/delayed_script_guard_regression.py ${PROJECT_SOURCE_DIR})
  set_tests_properties(delayed_script_guard PROPERTIES TIMEOUT 120)
endif()

# Cross-era raid review regression coverage (2026-10-28).
# Each fixture checks its applicable native era variants internally.
if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  foreach(_raid_regression IN ITEMS
    raid_activation
    melee_formation
    blackwing_movement_safety
    suppression_combat_station
    broodlord_formation
    suppression_assignment
    suppression_route
    suppression_room
    suppression_native
    blackwing_position
    blackwing_ground
    blackwing_target_policy
    blackwing_tank_assignment
    blackwing_support
    movement_dispatch
    chase_hazard_dispatch
    onyxia_native
    naxx_control_selection
    naxx_control_commands
    razuvious_pull
    naxxramas_perception
    naxxramas_roles
    naxxramas_preparation
    naxxramas_gothik_native
    wrath_horsemen
    zg_marli_phase
    boss_cast_position
    boss_cover
    dungeon_add_priority
    encounter_adds
    encounter_dispel
    hakkar_poison
    heigan_dance
    native_actor_hazards
    gluth_priority
    bot_command_status
    pull_approach
    naxxramas_burst
    naxxramas_lifecycle
    encounter_runtime
    encounter_destination_path
    encounter_movement_arbitration
    encounter_safe_hold
    encounter_planner_cache
    thekal_balance
    arlokk_vanish_binding
    classic_raid_pause
    gluth_roles
    zg_actor_hazards
    zg_native_summon_identity
    classic_raid_adapters
    classic_control
    classic_raid_offense
  )
    add_test(NAME ${_raid_regression} COMMAND ${Python3_EXECUTABLE}
      ${_arch4_playerbots_source}/tests/${_raid_regression}_regression.py)
    set_tests_properties(${_raid_regression} PROPERTIES TIMEOUT 180)
  endforeach()
  add_test(NAME raid_pet_admission COMMAND ${Python3_EXECUTABLE}
    ${_arch4_playerbots_source}/tests/raid_pet_admission_regression.py
    --core ${PROJECT_SOURCE_DIR} --era ONE)
  set_tests_properties(raid_pet_admission PROPERTIES TIMEOUT 180)
endif()

# October 29 upstream integration: preserve party recovery and native ownership.
if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME upstream_20261029 COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/upstream_20261029_regression.py ${PROJECT_SOURCE_DIR})
  set_tests_properties(upstream_20261029 PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  set_tests_properties(generic_raid_flee PROPERTIES TIMEOUT 180)
endif()

# Bounded port checks: shared BG policy, native event enums, dungeon interactions.
if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME battleground_mount_eligibility COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/battleground_mount_eligibility_regression.py)
  add_test(NAME battleground_assignment_policy COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/classic_battleground_policy_regression.py)
  add_test(NAME battleground_native_banner COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/classic_banner_regression.py --core ${PROJECT_SOURCE_DIR} --era ONE)
  add_test(NAME movement_path_clip COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/movement_path_clip_regression.py)
  foreach(check uldaman_altar ritual_summon mechanar_policy)
    add_test(NAME ${check} COMMAND ${Python3_EXECUTABLE} ${_arch4_playerbots_source}/tests/${check}_regression.py)
  endforeach()
  set_tests_properties(dungeon_add_priority encounter_dispel PROPERTIES ENVIRONMENT "MANTECH_NATIVE_CORE_ROOT=${PROJECT_SOURCE_DIR}/..")
  set_tests_properties(battleground_assignment_policy battleground_native_banner movement_path_clip uldaman_altar ritual_summon mechanar_policy PROPERTIES TIMEOUT 180)
endif()

if(WIN32 AND MSVC AND BUILD_PLAYERBOTS)
  add_test(NAME bot_workload COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_workload.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_hotpaths COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_hotpaths.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_runtime COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_runtime.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_startup COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_startup.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_admission COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_admission.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_sustained COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_sustained.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_turns COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_turns.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME bot_recovery COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/bot_recovery.py ${PROJECT_SOURCE_DIR} ${_arch4_playerbots_source} ONE)
  add_test(NAME startup_cost COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/startup_cost.py ${PROJECT_SOURCE_DIR})
  set_tests_properties(bot_workload bot_hotpaths bot_runtime bot_startup bot_admission bot_sustained bot_turns bot_recovery startup_cost PROPERTIES TIMEOUT 120)
endif()

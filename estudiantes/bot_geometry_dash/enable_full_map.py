"""Patch the existing strict Geode bridge without replacing unrelated local edits."""
from pathlib import Path
import shutil

path=Path('geode_bridge/src/main.cpp')
s=path.read_text(encoding='utf-8-sig')
marker='// FULL_MAP_EXPORT_V1'
if marker in s:
    print('Full map export already installed; no changes.'); raise SystemExit(0)
if '"strict_protocol_v1"' not in s or 'g_bridge.awaitingAction = false;' not in s:
    raise SystemExit('Expected strict_protocol_v1 bridge. No changes made.')
anchor='std::string buildStateJson(PlayLayer* pl, float lookaheadRange, size_t maxObjects) {'
cmd_anchor='                auto obj = parsed.unwrap();\n'
if s.count(anchor)!=1 or s.count(cmd_anchor)!=1:
    raise SystemExit('Local source differs from expected anchors. No changes made.')
func=r'''// FULL_MAP_EXPORT_V1
// Read-only snapshot of loaded objects. Does not execute a physics step.
bool sendFullMap(PlayLayer* pl) {
    if (!sendLine(matjson::makeObject({
        {"message", "map_begin"}, {"schema", 1},
        {"level_length", pl->m_levelLength},
        {"attempt_id", static_cast<int64_t>(g_bridge.attemptId)},
        {"step", static_cast<int64_t>(g_bridge.stepCount)}
    }).dump(matjson::NO_INDENTATION))) return false;
    int64_t count = 0;
    int64_t batchCount = 0;
    matjson::Value batch = matjson::Value::array();
    auto flush = [&]() -> bool {
        if (!batchCount) return true;
        bool ok = sendLine(matjson::makeObject({{"message", "map_objects"}, {"objects", batch}}).dump(matjson::NO_INDENTATION));
        batch = matjson::Value::array();
        batchCount = 0;
        return ok;
    };
    if (pl->m_objects) {
        for (auto* obj : CCArrayExt<GameObject*>(pl->m_objects)) {
            if (!obj) continue;
            auto [kind, subtype] = classifyObject(obj->m_objectType);
            auto pos = obj->getPosition();
            auto rect = obj->getObjectRect();
            batch.push(matjson::makeObject({
                {"id", static_cast<int>(obj->m_objectID)},
                {"type", static_cast<int>(obj->m_objectType)},
                {"kind", kind}, {"subtype", subtype},
                {"x", pos.x}, {"y", pos.y},
                {"cx", rect.getMidX()}, {"cy", rect.getMidY()},
                {"w", rect.size.width}, {"h", rect.size.height},
                {"rotation", obj->getRotation()}
            }));
            ++count; ++batchCount;
            if (batchCount >= 128 && !flush()) return false;
        }
    }
    if (!flush()) return false;
    return sendLine(matjson::makeObject({{"message", "map_end"}, {"count", count}}).dump(matjson::NO_INDENTATION));
}

'''
cmd=r'''                // Read-only map request; keep the current state waiting for an action.
                if (syncMode && obj.contains("export_map")) {
                    g_bridge.awaitingAction = sendFullMap(pl);
                    return;
                }
'''
backup=path.with_name('main.cpp.before_full_map.bak')
if backup.exists(): raise SystemExit(f'Backup already exists: {backup}; no changes made.')
shutil.copy2(path,backup)
path.write_text(s.replace(anchor,func+anchor).replace(cmd_anchor,cmd_anchor+cmd),encoding='utf-8')
print(f'Patched {path}; backup: {backup}. Rebuild Geode.')

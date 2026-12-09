#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#endif

#include <Geode/Geode.hpp>
#include <Geode/modify/GJBaseGameLayer.hpp>
#include <Geode/modify/PlayLayer.hpp>
#include <matjson.hpp>

#include <algorithm>
#include <array>
#include <cstdint>
#include <string>
#include <vector>

using namespace geode::prelude;

namespace {

enum ObjectKind : int {
    KIND_NONE = 0,
    KIND_SOLID = 1,
    KIND_HAZARD = 2,
    KIND_SLOPE = 3,
    KIND_ORB = 4,
    KIND_PAD = 5,
    KIND_PORTAL = 6,
};

struct LookaheadObj {
    float dx;
    float dy;
    float w;
    float h;
    int kind;
    int subtype;
};

struct BridgeState {
    bool initialized = false;
    bool prevHold = false;
    bool pendingDead = false;
    bool pendingWon = false;
    uint64_t stepCount = 0;
    uint64_t attemptId = 0;
    bool awaitingAction = false;
    std::string recvBuffer;

#ifdef _WIN32
    SOCKET listenSock = INVALID_SOCKET;
    SOCKET clientSock = INVALID_SOCKET;
#endif
};

BridgeState g_bridge;

const char* playerModeName(PlayerObject* p) {
    if (!p) return "cubo";
    if (p->m_isShip) return "nave";
    if (p->m_isBall) return "bola";
    if (p->m_isBird) return "ovni";
    if (p->m_isDart) return "onda";
    if (p->m_isRobot) return "robot";
    if (p->m_isSpider) return "arana";
    if (p->m_isSwing) return "swing";
    return "cubo";
}

// Map Geometry Dash GameObjectType to our compact cross-simulator kind + subtype.
// Purely decorative objects return KIND_NONE and are filtered out.
std::pair<int, int> classifyObject(GameObjectType t) {
    switch (t) {
        case GameObjectType::Solid:
        case GameObjectType::Breakable:
            return {KIND_SOLID, static_cast<int>(t)};

        case GameObjectType::Hazard:
        case GameObjectType::AnimatedHazard:
            return {KIND_HAZARD, static_cast<int>(t)};

        case GameObjectType::Slope:
            return {KIND_SLOPE, static_cast<int>(t)};

        case GameObjectType::YellowJumpRing:
        case GameObjectType::PinkJumpRing:
        case GameObjectType::GravityRing:
        case GameObjectType::GreenRing:
        case GameObjectType::DropRing:
        case GameObjectType::RedJumpRing:
        case GameObjectType::CustomRing:
        case GameObjectType::DashRing:
        case GameObjectType::GravityDashRing:
        case GameObjectType::SpiderOrb:
        case GameObjectType::TeleportOrb:
            return {KIND_ORB, static_cast<int>(t)};

        case GameObjectType::YellowJumpPad:
        case GameObjectType::PinkJumpPad:
        case GameObjectType::GravityPad:
        case GameObjectType::RedJumpPad:
        case GameObjectType::SpiderPad:
            return {KIND_PAD, static_cast<int>(t)};

        case GameObjectType::InverseGravityPortal:
        case GameObjectType::NormalGravityPortal:
        case GameObjectType::GravityTogglePortal:
        case GameObjectType::ShipPortal:
        case GameObjectType::CubePortal:
        case GameObjectType::BallPortal:
        case GameObjectType::UfoPortal:
        case GameObjectType::WavePortal:
        case GameObjectType::RobotPortal:
        case GameObjectType::SpiderPortal:
        case GameObjectType::SwingPortal:
        case GameObjectType::RegularSizePortal:
        case GameObjectType::MiniSizePortal:
        case GameObjectType::InverseMirrorPortal:
        case GameObjectType::NormalMirrorPortal:
        case GameObjectType::DualPortal:
        case GameObjectType::SoloPortal:
        case GameObjectType::TeleportPortal:
        case GameObjectType::Modifier:
            return {KIND_PORTAL, static_cast<int>(t)};

        default:
            return {KIND_NONE, 0};
    }
}

#ifdef _WIN32
void setNonBlocking(SOCKET s, bool nb) {
    u_long mode = nb ? 1 : 0;
    ioctlsocket(s, FIONBIO, &mode);
}

void closeClient() {
    if (g_bridge.clientSock != INVALID_SOCKET) {
        closesocket(g_bridge.clientSock);
        g_bridge.clientSock = INVALID_SOCKET;
    }
    g_bridge.recvBuffer.clear();
    g_bridge.awaitingAction = false;
}

void ensureServerStarted(int port) {
    if (!g_bridge.initialized) {
        WSADATA wsa{};
        if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
            log::error("WSAStartup failed");
            return;
        }
        g_bridge.initialized = true;
    }

    if (g_bridge.listenSock != INVALID_SOCKET) {
        return;
    }

    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) {
        log::error("Failed to create TCP socket: {}", WSAGetLastError());
        return;
    }

    int yes = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&yes), sizeof(yes));

    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<uint16_t>(port));
    inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);

    if (bind(s, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR) {
        log::error("TCP bind on 127.0.0.1:{} failed: {}", port, WSAGetLastError());
        closesocket(s);
        return;
    }

    if (listen(s, 1) == SOCKET_ERROR) {
        log::error("TCP listen failed: {}", WSAGetLastError());
        closesocket(s);
        return;
    }

    setNonBlocking(s, true);
    g_bridge.listenSock = s;
    log::info("GD RL Bridge listening on 127.0.0.1:{}", port);
}

void acceptClientIfWaiting() {
    if (g_bridge.listenSock == INVALID_SOCKET || g_bridge.clientSock != INVALID_SOCKET) {
        return;
    }
    SOCKET c = accept(g_bridge.listenSock, nullptr, nullptr);
    if (c != INVALID_SOCKET) {
        int nodelay = 1;
        setsockopt(c, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&nodelay), sizeof(nodelay));
        setNonBlocking(c, true);
        g_bridge.clientSock = c;
        g_bridge.recvBuffer.clear();
        g_bridge.awaitingAction = false;
        log::info("RL Python client connected");
    }
}

bool sendLine(const std::string& line) {
    if (g_bridge.clientSock == INVALID_SOCKET) {
        return false;
    }
    std::string payload = line;
    payload.push_back('\n');
    size_t sentTotal = 0;
    while (sentTotal < payload.size()) {
        int n = send(
            g_bridge.clientSock,
            payload.data() + sentTotal,
            static_cast<int>(payload.size() - sentTotal),
            0
        );
        if (n == SOCKET_ERROR) {
            int err = WSAGetLastError();
            if (err == WSAEWOULDBLOCK) {
                continue;
            }
            log::warn("RL client send error {}, closing client", err);
            closeClient();
            return false;
        }
        sentTotal += static_cast<size_t>(n);
    }
    return true;
}

bool readLineWithTimeout(std::string& outLine, int timeoutMs) {
    if (g_bridge.clientSock == INVALID_SOCKET) {
        return false;
    }

    auto extractLine = [&]() -> bool {
        auto pos = g_bridge.recvBuffer.find('\n');
        if (pos == std::string::npos) return false;
        outLine = g_bridge.recvBuffer.substr(0, pos);
        g_bridge.recvBuffer.erase(0, pos + 1);
        return true;
    };

    if (extractLine()) return true;

    fd_set readSet;
    FD_ZERO(&readSet);
    FD_SET(g_bridge.clientSock, &readSet);

    timeval tv{};
    tv.tv_sec = timeoutMs / 1000;
    tv.tv_usec = (timeoutMs % 1000) * 1000;

    int ready = select(0, &readSet, nullptr, nullptr, timeoutMs >= 0 ? &tv : nullptr);
    if (ready <= 0) {
        return false;
    }

    std::array<char, 2048> buf{};
    int n = recv(g_bridge.clientSock, buf.data(), static_cast<int>(buf.size()), 0);
    if (n == 0) {
        log::info("RL client disconnected");
        closeClient();
        return false;
    }
    if (n == SOCKET_ERROR) {
        int err = WSAGetLastError();
        if (err != WSAEWOULDBLOCK) {
            closeClient();
        }
        return false;
    }
    g_bridge.recvBuffer.append(buf.data(), static_cast<size_t>(n));
    return extractLine();
}
#else
void ensureServerStarted(int) {}
void acceptClientIfWaiting() {}
bool sendLine(const std::string&) { return false; }
bool readLineWithTimeout(std::string&, int) { return false; }
#endif

// FULL_MAP_EXPORT_V1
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

std::string buildStateJson(PlayLayer* pl, float lookaheadRange, size_t maxObjects) {
    PlayerObject* p1 = pl->m_player1;
    CCPoint pos = p1 ? p1->getPosition() : CCPoint{0.f, 0.f};

    std::vector<LookaheadObj> nearby;
    if (pl->m_objects) {
        for (auto* obj : CCArrayExt<GameObject*>(pl->m_objects)) {
            if (!obj) continue;
            auto [kind, subtype] = classifyObject(obj->m_objectType);
            if (kind == KIND_NONE) continue;

            CCPoint opos = obj->getPosition();
            float dx = opos.x - pos.x;
            if (dx < -60.f || dx > lookaheadRange) continue;

            CCRect rect = obj->getObjectRect();
            float cy = rect.getMidY();
            nearby.push_back(LookaheadObj{
                dx,
                cy - pos.y,
                rect.size.width,
                rect.size.height,
                kind,
                subtype,
            });
        }
    }

    if (nearby.size() > maxObjects) {
        std::partial_sort(
            nearby.begin(),
            nearby.begin() + static_cast<std::ptrdiff_t>(maxObjects),
            nearby.end(),
            [](const LookaheadObj& a, const LookaheadObj& b) { return a.dx < b.dx; }
        );
        nearby.resize(maxObjects);
    } else {
        std::sort(
            nearby.begin(),
            nearby.end(),
            [](const LookaheadObj& a, const LookaheadObj& b) { return a.dx < b.dx; }
        );
    }

    matjson::Value objectsArr = matjson::Value::array();
    for (const auto& o : nearby) {
        matjson::Value item = matjson::Value::array();
        item.push(o.dx);
        item.push(o.dy);
        item.push(o.w);
        item.push(o.h);
        item.push(o.kind);
        item.push(o.subtype);
        objectsArr.push(item);
    }

    bool dead = (p1 && p1->m_isDead) ||
        (pl->m_gameState.m_isDualMode &&
         pl->m_player2 && pl->m_player2->m_isDead);
    bool won = g_bridge.pendingWon;
    const double length = pl->m_levelLength;
    const double percent = won ? 100.0 : (length > 0 ? std::clamp(100.0 * pos.x / length, 0.0, 100.0) : 0.0);

    matjson::Value state = matjson::makeObject({
        {"x", pos.x},
        {"y", pos.y},
        {"vy", p1 ? p1->m_yVelocity : 0.0},
        {"on_ground", p1 ? p1->m_isOnGround : false},
        {"upside_down", p1 ? p1->m_isUpsideDown : false},
        {"mini", p1 ? (p1->m_vehicleSize < 0.9f) : false},
        {"speed", p1 ? p1->m_playerSpeed : 1.0f},
        {"mode", playerModeName(p1)},
        {"dual", pl->m_gameState.m_isDualMode},
        {"prev_hold", g_bridge.prevHold},
        {"percent", percent},
        {"debug_native_percent", pl->getCurrentPercent()},
        {"level_length", pl->m_levelLength},
        {"dead", dead},
        {"debug_bridge_revision", "strict_protocol_v1"},
        {"debug_sync_mode", Mod::get()->getSettingValue<bool>("sync_mode")},
        {"debug_auto_restart", Mod::get()->getSettingValue<bool>("auto_restart")},
        {"debug_pending_dead", g_bridge.pendingDead},
        {"debug_player_dead", p1 ? p1->m_isDead : false},
        {"won", won},
        {"debug_pending_won", g_bridge.pendingWon},
        {"debug_level_completed", pl->m_hasCompletedLevel},
        {"step", static_cast<int64_t>(g_bridge.stepCount)},
        {"attempt_id", static_cast<int64_t>(g_bridge.attemptId)},
        {"objects", objectsArr},
    });

    return state.dump(matjson::NO_INDENTATION);
}

}  // namespace

class $modify(BridgePlayLayer, PlayLayer) {
    bool init(GJGameLevel* level, bool useReplay, bool dontCreateObjects) {
        if (!PlayLayer::init(level, dontCreateObjects)) {
            return false;
        }
        if (Mod::get()->getSettingValue<bool>("enabled")) {
            int port = static_cast<int>(Mod::get()->getSettingValue<int64_t>("port"));
            ensureServerStarted(port);
        }
        g_bridge.prevHold = false;
        g_bridge.pendingDead = false;
        g_bridge.pendingWon = false;
        g_bridge.stepCount = 0;
        ++g_bridge.attemptId;
        return true;
    }

    void resetLevel() {
        PlayLayer::resetLevel();
        g_bridge.prevHold = false;
        g_bridge.pendingDead = false;
        g_bridge.pendingWon = false;
        g_bridge.stepCount = 0;
        ++g_bridge.attemptId;
    }

    void destroyPlayer(PlayerObject* player, GameObject* obj) {
    PlayLayer::destroyPlayer(player, obj);

    if (player &&
        (player == this->m_player1 || player == this->m_player2) &&
        player->m_isDead) {
        g_bridge.pendingDead = true;
    }
}

    void levelComplete() {
        g_bridge.pendingWon = true;
        PlayLayer::levelComplete();
    }
};

class $modify(BridgeBaseGameLayer, GJBaseGameLayer) {
    void update(float dt) {
        auto* pl = typeinfo_cast<PlayLayer*>(this);
        if (!pl || !Mod::get()->getSettingValue<bool>("enabled")) {
            GJBaseGameLayer::update(dt);
            return;
        }

        int port = static_cast<int>(Mod::get()->getSettingValue<int64_t>("port"));
        ensureServerStarted(port);
        acceptClientIfWaiting();

#ifdef _WIN32
        if (g_bridge.clientSock == INVALID_SOCKET) {
            if (g_bridge.prevHold) {
                this->handleButton(false, 1, true);
                g_bridge.prevHold = false;
            }
            GJBaseGameLayer::update(dt);
            return;
        }
#else
        GJBaseGameLayer::update(dt);
        return;
#endif

        bool syncMode = Mod::get()->getSettingValue<bool>("sync_mode");
        double speedScale = Mod::get()->getSettingValue<double>("speed_scale");
        bool autoRestart = Mod::get()->getSettingValue<bool>("auto_restart");
        float lookahead = static_cast<float>(Mod::get()->getSettingValue<double>("lookahead_range"));
        size_t maxObjects = static_cast<size_t>(Mod::get()->getSettingValue<int64_t>("max_objects"));

        // In synchronous mode publish exactly one state until a full action arrives.
        if (!syncMode || !g_bridge.awaitingAction) {
            if (!sendLine(buildStateJson(pl, lookahead, maxObjects))) return;
            g_bridge.awaitingAction = syncMode;
        }

        bool isTerminal = g_bridge.pendingWon ||
            (pl->m_player1 && pl->m_player1->m_isDead) ||
            (pl->m_gameState.m_isDualMode &&
             pl->m_player2 && pl->m_player2->m_isDead);
        if (isTerminal && autoRestart) {
            if (g_bridge.prevHold) {
                this->handleButton(false, 1, true);
                g_bridge.prevHold = false;
            }
            g_bridge.awaitingAction = false;
            pl->resetLevel();
            return;
        }

        bool desiredHold = g_bridge.prevHold;
        bool wantReset = false;

        std::string cmdLine;
        int waitMs = syncMode ? 250 : 0;
        bool gotCommand = readLineWithTimeout(cmdLine, waitMs);
        if (gotCommand) {
            g_bridge.awaitingAction = false;
            if (auto parsed = matjson::parse(cmdLine)) {
                auto obj = parsed.unwrap();
                // Read-only map request; keep the current state waiting for an action.
                if (syncMode && obj.contains("export_map")) {
                    g_bridge.awaitingAction = sendFullMap(pl);
                    return;
                }
                if (obj.contains("hold")) {
                    if (auto h = obj["hold"].asBool()) {
                        desiredHold = h.unwrap();
                    } else if (auto hi = obj["hold"].asInt()) {
                        desiredHold = (hi.unwrap() != 0);
                    }
                }
                if (obj.contains("reset")) {
                    if (auto r = obj["reset"].asBool()) {
                        wantReset = r.unwrap();
                    } else if (auto ri = obj["reset"].asInt()) {
                        wantReset = (ri.unwrap() != 0);
                    }
                }
            }
        }

        // A timeout must not advance the game or emit a duplicate state.
        if (syncMode && !gotCommand) {
#ifdef _WIN32
            if (g_bridge.clientSock == INVALID_SOCKET && g_bridge.prevHold) {
                this->handleButton(false, 1, true);
                g_bridge.prevHold = false;
            }
#endif
            return;
        }
        if (wantReset) {
            if (g_bridge.prevHold) {
                this->handleButton(false, 1, true);
                g_bridge.prevHold = false;
            }
            g_bridge.awaitingAction = false;
            pl->resetLevel();
            return;
        }

        // A terminal state is held until the client explicitly resets the attempt.
        if (syncMode && isTerminal) return;

        if (desiredHold != g_bridge.prevHold) {
            this->handleButton(desiredHold, 1, true);
            g_bridge.prevHold = desiredHold;
        }

        g_bridge.stepCount += 1;
        GJBaseGameLayer::update(dt * static_cast<float>(speedScale));
    }
};

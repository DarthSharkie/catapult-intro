--[[
Launch smoke test.  Run in a playtest with at least one player, in the Server datamodel, for
example through the Studio MCP server's execute_luau tool.  It builds a spare catapult, loads and
fires every projectile through Catapult:Load and Catapult:Launch, and raises an error if the arm
does not swing or the projectile does not fly.  It does not exercise the ProximityPrompts.

Each projectile rests before launch, long enough to fall asleep.
]]
local Players = game:GetService("Players")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")

local Catapult = require(ServerScriptService.Catapult)

local REST_BEFORE_LAUNCH = 3
local FLIGHT_TIME = 2
local MIN_SWING = 60 -- degrees
local MIN_DISTANCE = 30 -- studs, horizontal

local player = assert(Players:GetPlayers()[1], "start a playtest with a player first")
local realPlatform = assert(Workspace.ActiveCatapultPlatforms:GetChildren()[1], "no catapult has spawned")

-- opposite the player's catapult, over the terrain
local catapult = Catapult.new(player, CFrame.Angles(0, math.pi, 0) * realPlatform:GetPivot())
task.wait(2)

local report, failures = {}, 0
for material, template in catapult.projectiles do
    catapult:Load(template, player)
    local ball = catapult.payload.Instance
    task.wait(REST_BEFORE_LAUNCH)

    local start = ball.Position
    local swing, distance = 0, 0
    local launchedAt = os.clock()
    catapult:Launch(player)
    while os.clock() - launchedAt < FLIGHT_TIME and ball.Parent do
        task.wait()
        swing = math.max(swing, -catapult.launcherHinge.CurrentAngle)
        distance = math.max(distance, ((ball.Position - start) * Vector3.new(1, 0, 1)).Magnitude)
    end

    local passed = swing >= MIN_SWING and distance >= MIN_DISTANCE
    if not passed then
        failures += 1
    end
    table.insert(
        report,
        string.format("%s %s: swing=%.0f distance=%.0f", passed and "PASS" or "FAIL", material, swing, distance)
    )
    ball:Destroy()
    task.wait(1)
end

catapult:Destroy()

local summary = table.concat(report, "\n")
assert(failures == 0, string.format("%d launches failed\n%s", failures, summary))
return summary

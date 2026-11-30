--[[
Launch smoke test.  Run in a playtest with at least one player, in the Server datamodel, for
example through the Studio MCP server's execute_luau tool.  It builds a spare catapult, loads and
throws every projectile through Catapult:Load and Catapult:Launch, and raises an error if a
projectile does not stay in the cup while aiming, does not follow the planned path, does not fly,
is not owned by the server, or the catapult does not become ready again.  It does not exercise the
ProximityPrompts, the DragDetector or anything a client draws.

The catapult is aimed quickly aside and back by moving the swivel, as the DragDetector does.  The
throw is straight ahead, clear of the walls between the players' slices.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")

local Catapult = require(ServerScriptService.Catapult)
local ThrowPath = require(ReplicatedStorage.ThrowPath)

local AIM_ANGLE = 60 -- degrees
local AIM_TIME = 0.4
local MAX_DRIFT = 0.5 -- studs, relative to the arm
local CHECKED_FLIGHT = 0.4 -- s after the release, before anything should be in the way
local MAX_PATH_ERROR = 3 -- studs
local FLIGHT_TIME = 2
local MIN_DISTANCE = 30 -- studs, horizontal

local player = assert(Players:GetPlayers()[1], "start a playtest with a player first")
local realPlatform = assert(Workspace.ActiveCatapultPlatforms:GetChildren()[1], "no catapult has spawned")

-- well above the player's catapult, so that nothing is in the way
local catapult = Catapult.new(player, realPlatform:GetPivot() + Vector3.yAxis * 150)
task.wait(1)

local swivel = catapult.platform.Catapult.Swivel

local function aim(degrees: number)
    local pivot = CFrame.new(swivel.Att_Swivel_Platform.WorldPosition)
    local start = swivel.CFrame
    local elapsed = 0
    while elapsed < AIM_TIME do
        elapsed = math.min(elapsed + RunService.Heartbeat:Wait(), AIM_TIME)
        local turn = CFrame.Angles(0, math.rad(degrees) * elapsed / AIM_TIME, 0)
        swivel.CFrame = pivot * turn * pivot:Inverse() * start
    end
end

-- distance from the planned path, allowing for a small difference in timing
local function pathError(throw: ThrowPath.Throw, position: Vector3, flightTime: number): number
    local closest = math.huge
    for step = -100, 100 do
        local time = math.max(flightTime + step / 1000, 0)
        closest = math.min(closest, (ThrowPath.flightPosition(throw, time) - position).Magnitude)
    end
    return closest
end

local report, failures = {}, 0

local function throwOne(material: string, power: number, angle: number)
    catapult:SetPower(power)
    catapult:SetReleaseAngle(angle)
    catapult:Load(catapult.projectiles[material], player)
    local ball = catapult.payload.Instance
    task.wait(0.5)

    local loaded = catapult.armature.CFrame:PointToObjectSpace(ball.Position)
    aim(AIM_ANGLE)
    task.wait(0.3)
    local drift = (catapult.armature.CFrame:PointToObjectSpace(ball.Position) - loaded).Magnitude
    aim(-AIM_ANGLE)
    task.wait(0.3)

    local start = ball.Position
    catapult:Launch(player)
    local throw = catapult.lastThrow
    local released = throw.startTime + throw.swingTime
    local worst, distance, owned, samples = 0, 0, true, 0
    while Workspace:GetServerTimeNow() < released + FLIGHT_TIME and ball.Parent do
        RunService.PostSimulation:Wait()
        local flightTime = Workspace:GetServerTimeNow() - released
        -- allow a few frames for the release itself
        if flightTime > 0.1 and flightTime < CHECKED_FLIGHT then
            worst = math.max(worst, pathError(throw, ball.Position, flightTime))
            owned = owned and ball:GetNetworkOwner() == nil
            samples += 1
        end
        distance = math.max(distance, ((ball.Position - start) * Vector3.new(1, 0, 1)).Magnitude)
    end
    ball:Destroy()
    task.wait(math.max(throw.cycleTime - FLIGHT_TIME, 0) + 0.3)

    local ready = catapult.thrown == nil
        and swivel.DragDetector_Swivel.Enabled
        and catapult.projectiles[material].Instance.ProximityPrompt.Enabled
        and not catapult.launchButton.ProximityPrompt.Enabled
    local passed = drift <= MAX_DRIFT
        and samples > 0
        and worst <= MAX_PATH_ERROR
        and distance >= MIN_DISTANCE
        and owned
        and ready
    if not passed then
        failures += 1
    end
    table.insert(
        report,
        string.format(
            "%s %s power=%d angle=%d: drift=%.2f pathError=%.2f distance=%.0f owned=%s ready=%s",
            passed and "PASS" or "FAIL",
            material,
            power,
            angle,
            drift,
            worst,
            distance,
            tostring(owned),
            tostring(ready)
        )
    )
end

for material in catapult.projectiles do
    throwOne(material, 5, 90)
end
for _, setting in { { 1, 45 }, { 15, 45 }, { 15, 150 }, { 5, 10 } } do
    throwOne("Leather", setting[1], setting[2])
end

-- unloading, then loading again
catapult:Load(catapult.projectiles.Leather, player)
local unloaded = catapult.payload.Instance
task.wait(0.5)
catapult:Unload()
catapult:Load(catapult.projectiles.Rock, player)
if unloaded.Parent or not catapult.payload then
    failures += 1
    table.insert(report, "FAIL unload")
end

catapult:Destroy()

local summary = table.concat(report, "\n")
assert(failures == 0, string.format("%d checks failed\n%s", failures, summary))
return summary

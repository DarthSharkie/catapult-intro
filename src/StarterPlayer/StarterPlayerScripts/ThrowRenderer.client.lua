--[[
Draws throws on this client: it swings the arm, and moves a stand-in for the ball.  The server's
ball stays hidden, because it is replicated noticeably later than the parts it hits.  The stand-in
follows the planned path, and then the states which the server reports, which keeps its impacts in
step with the targets.  Nothing here affects the game: the server decides what is hit.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local ThrowPath = require(ReplicatedStorage:WaitForChild("ThrowPath"))
local events = ReplicatedStorage:WaitForChild("Events")
local throwEvent = events:WaitForChild("ThrowEvent")
local throwStateEvent = events:WaitForChild("ThrowStateEvent")

-- Throws are drawn behind the server's clock by the time its messages take to arrive, plus this
-- allowance (s) for the targets' replication and for uneven arrival
local DELAY_MARGIN = 0.07
local INITIAL_TRANSIT = 0.05
local MAX_DELAY = 0.5
-- fastest change to the delay (s per s), slow enough not to be noticed
local DELAY_CHANGE_RATE = 0.2
-- longest the stand-in carries on (s) past the newest state it has
local MAX_EXTRAPOLATION = 0.1
-- gives up on a throw (s) whose ball never goes away
local MAX_THROW_TIME = 40

type State = { time: number, position: Vector3, velocity: Vector3 }

-- how long the server's states take to arrive, smoothed, and the delay in use
local transit = INITIAL_TRANSIT
local delay = INITIAL_TRANSIT + DELAY_MARGIN

-- states received for each ball being drawn, oldest first
local states: { [BasePart]: { State } } = {}
-- the latest throw by each arm, which alone may move it
local latest: { [Motor6D]: {} } = {}

throwStateEvent.OnClientEvent:Connect(function(ball: BasePart, time: number, position: Vector3, velocity: Vector3)
    transit += (Workspace:GetServerTimeNow() - time - transit) * 0.05
    local history = ball and states[ball]
    -- unreliable events may arrive out of order
    if history and (#history == 0 or time > history[#history].time) then
        table.insert(history, { time = time, position = position, velocity = velocity })
    end
end)

RunService.PreSimulation:Connect(function(deltaTime: number)
    local change = DELAY_CHANGE_RATE * deltaTime
    local wanted = math.clamp(transit + DELAY_MARGIN, 0, MAX_DELAY)
    delay += math.clamp(wanted - delay, -change, change)
end)

local function makeStandIn(ball: BasePart): BasePart
    local standIn = ball:Clone()
    for _, child in standIn:GetChildren() do
        if
            child:IsA("ProximityPrompt")
            or child:IsA("JointInstance")
            or child:IsA("Constraint")
            or child:IsA("WeldConstraint")
        then
            child:Destroy()
        end
    end
    standIn.Name = "ThrownBallStandIn"
    standIn.Anchored = true
    standIn.CanCollide = false
    standIn.CanQuery = false
    standIn.CanTouch = false
    standIn.LocalTransparencyModifier = 0
    return standIn
end

-- Where the ball was at a time on the server's clock, after its release
local function flightAt(throw: ThrowPath.Throw, history: { State }, time: number): Vector3
    -- discard states which are no longer needed, keeping one at or before the time
    while history[2] and history[2].time <= time do
        table.remove(history, 1)
    end

    local before, after = history[1], history[2]
    if not before or time < before.time then
        -- nothing has been hit before the first state, so the plan holds
        return ThrowPath.flightPosition(throw, time - throw.startTime - throw.swingTime)
    end
    if after then
        return before.position:Lerp(after.position, (time - before.time) / (after.time - before.time))
    end
    local ahead = math.min(time - before.time, MAX_EXTRAPOLATION)
    return before.position + before.velocity * ahead
end

throwEvent.OnClientEvent:Connect(function(platform: Model, ball: BasePart, throw: ThrowPath.Throw)
    -- either may not exist on this client
    if not platform or not ball then
        return
    end
    local swivel = platform:WaitForChild("Catapult"):WaitForChild("Swivel") :: BasePart
    local motor = swivel:WaitForChild("ArmMotor") :: Motor6D

    local token = {}
    latest[motor] = token
    local history: { State } = {}
    states[ball] = history

    local standIn = makeStandIn(ball)
    standIn.Parent = Workspace

    local flying = true
    local connection: RBXScriptConnection
    connection = RunService.PreSimulation:Connect(function()
        local now = Workspace:GetServerTimeNow()
        local time = now - delay - throw.startTime

        local swinging = latest[motor] == token and time < throw.cycleTime
        if latest[motor] == token then
            motor.Transform = CFrame.Angles(math.rad(ThrowPath.armAngle(throw, time)), 0, 0)
        end

        if flying then
            if ball.Parent and time < MAX_THROW_TIME then
                ball.LocalTransparencyModifier = 1
                if time < throw.swingTime then
                    local hinge = swivel.CFrame * motor.C0
                    standIn.Position = ThrowPath.cupPosition(hinge, throw.cup, ThrowPath.armAngle(throw, time))
                else
                    standIn.Position = flightAt(throw, history, now - delay)
                end
            else
                flying = false
                standIn:Destroy()
                states[ball] = nil
            end
        end

        if not swinging and not flying then
            connection:Disconnect()
            if latest[motor] == token then
                latest[motor] = nil
            end
        end
    end)
end)

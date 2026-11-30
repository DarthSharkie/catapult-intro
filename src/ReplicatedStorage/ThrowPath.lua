--[[
The throw, as numbers shared by the server and every client.

The server plans a throw from the catapult's settings and the weight of the ball.  The arm swing is
animation, and the ball flies a parabola from the release point.  The server moves the real ball
along it with ordinary physics, while each client draws the swing and the flight from the same plan.

Angles are in degrees.  The arm angle is 0 at rest and rises as the arm swings.
]]
local ThrowPath = {}

-- Launch speed (studs/s) = SPEED_SCALE * power ^ POWER_EXPONENT * mass ^ -MASS_EXPONENT * angle factor.
-- These were fitted to the earlier physics-driven catapult, and are free to tune.
local SPEED_SCALE = 250
local POWER_EXPONENT = 0.53
local MASS_EXPONENT = 0.34
-- { release angle setting, value }, interpolated in between
local SPEED_FACTOR = { { 10, 0.5 }, { 30, 0.72 }, { 60, 0.95 }, { 90, 1 }, { 150, 1 } }
-- elevation of the throw above the horizontal
local ELEVATION = { { 10, 74 }, { 30, 57 }, { 60, 42 }, { 90, 35 }, { 120, 28 }, { 150, 20 } }

-- bounds (s) on the swing up to the release, so that it can always be seen
local MIN_SWING_TIME = 0.15
local MAX_SWING_TIME = 0.8
local MAX_FOLLOW_TIME = 0.5
local HOLD_TIME = 0.4
local RETURN_TIME = 0.8

export type Throw = {
    startTime: number, -- on the Workspace:GetServerTimeNow clock
    releaseAngle: number, -- arm angle at which the ball leaves the cup
    finalAngle: number, -- arm angle at the end of the swing
    swingTime: number, -- from the start to the release
    followTime: number, -- from the release to the end of the swing
    cycleTime: number, -- from the start until the arm is at rest again
    cup: Vector3, -- the resting ball, in the space of the arm's hinge
    origin: Vector3, -- the ball at release, in the world
    velocity: Vector3, -- the ball at release
    gravity: number,
}

local function interpolate(points: { { number } }, x: number): number
    if x <= points[1][1] then
        return points[1][2]
    end
    for i = 2, #points do
        local low, high = points[i - 1], points[i]
        if x <= high[1] then
            return low[2] + (high[2] - low[2]) * (x - low[1]) / (high[1] - low[1])
        end
    end
    return points[#points][2]
end

-- The position of the resting ball once the arm has turned about its hinge.  The hinge turns about
-- its X axis.
function ThrowPath.cupPosition(hinge: CFrame, cup: Vector3, armAngle: number): Vector3
    return (hinge * CFrame.Angles(math.rad(armAngle), 0, 0)):PointToWorldSpace(cup)
end

-- hinge: the arm's hinge, with its X axis oriented so that a positive turn raises the cup
-- ball: the resting ball's position
function ThrowPath.plan(
    hinge: CFrame,
    ball: Vector3,
    mass: number,
    power: number,
    angleSetting: number,
    gravity: number,
    startTime: number
): Throw
    local cup = hinge:PointToObjectSpace(ball)
    local arm = ball - hinge.Position
    local forward = (-arm * Vector3.new(1, 0, 1)).Unit
    local initial = hinge.XVector:Cross(arm)
    local restElevation = math.deg(math.atan2(initial.Y, initial:Dot(forward)))

    local speed = SPEED_SCALE * power ^ POWER_EXPONENT * mass ^ -MASS_EXPONENT * interpolate(SPEED_FACTOR, angleSetting)
    local elevation = interpolate(ELEVATION, angleSetting)
    -- release where the cup is already travelling in the direction of the throw
    local releaseAngle = math.clamp(restElevation - elevation, 0, angleSetting)

    -- a steady acceleration which leaves the cup moving as fast as the ball
    local radius = (arm - hinge.XVector * arm:Dot(hinge.XVector)).Magnitude
    local swingTime = math.clamp(2 * math.rad(releaseAngle) * radius / speed, MIN_SWING_TIME, MAX_SWING_TIME)
    local followTime = math.min(2 * math.rad(angleSetting - releaseAngle) * radius / speed, MAX_FOLLOW_TIME)

    local radians = math.rad(elevation)
    return {
        startTime = startTime,
        releaseAngle = releaseAngle,
        finalAngle = angleSetting,
        swingTime = swingTime,
        followTime = followTime,
        cycleTime = swingTime + followTime + HOLD_TIME + RETURN_TIME,
        cup = cup,
        origin = ThrowPath.cupPosition(hinge, cup, releaseAngle),
        velocity = speed * (forward * math.cos(radians) + Vector3.yAxis * math.sin(radians)),
        gravity = gravity,
    }
end

-- time: seconds since the start of the throw
function ThrowPath.armAngle(throw: Throw, time: number): number
    if time <= 0 or time >= throw.cycleTime then
        return 0
    end
    if time < throw.swingTime then
        return throw.releaseAngle * (time / throw.swingTime) ^ 2
    end
    local followed = time - throw.swingTime
    if followed < throw.followTime then
        local remaining = 1 - followed / throw.followTime
        return throw.finalAngle - (throw.finalAngle - throw.releaseAngle) * remaining ^ 2
    end
    local returned = (followed - throw.followTime - HOLD_TIME) / RETURN_TIME
    if returned <= 0 then
        return throw.finalAngle
    end
    -- ease in and out
    return throw.finalAngle * (1 - returned * returned * (3 - 2 * returned))
end

-- flightTime: seconds since the release
function ThrowPath.flightPosition(throw: Throw, flightTime: number): Vector3
    return throw.origin + throw.velocity * flightTime - Vector3.yAxis * (throw.gravity * flightTime ^ 2 / 2)
end

return ThrowPath

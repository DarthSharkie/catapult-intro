local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")
local RunService = game:GetService("RunService")
local ServerScriptService = game:GetService("ServerScriptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- modules
local Projectile = require(ServerScriptService:WaitForChild("Projectile"))
local ThrowPath = require(ReplicatedStorage:WaitForChild("ThrowPath"))

-- events
local catapultLaunchEvent = ServerScriptService:WaitForChild("CatapultLaunchEvent")
local catapultUnloadEvent = ServerScriptService:WaitForChild("CatapultUnloadEvent")
local targetPlatformResetEvent = ServerScriptService:WaitForChild("TargetPlatformResetEvent")
local throwEvent = ReplicatedStorage:WaitForChild("Events"):WaitForChild("ThrowEvent")
local throwStateEvent = ReplicatedStorage:WaitForChild("Events"):WaitForChild("ThrowStateEvent")

-- local constants
local POWER_INITIAL_VALUE = 5
local POWER_MIN = 1
local POWER_MAX = 15
local RELEASE_ANGLE_INITIAL_VALUE = 90
local RELEASE_ANGLE_QUANTUM = 5
local RELEASE_ANGLE_MIN = 10
local RELEASE_ANGLE_MAX = 150
-- notice (s) given to clients, so that they can all start a throw together
local THROW_LEAD_TIME = 0.1

local PROJECTILES = {
    -- left side
    Ice = CFrame.new(23.87, 2.07, -2.79),
    Wood = CFrame.new(24.76, 2.04, 1.32),
    Marble = CFrame.new(24.904, 2.04, 5.46),
    Leather = CFrame.new(24.33, 2.04, 9.82),
    -- right side
    Plastic = CFrame.new(-24.097, 1.886, -2.53),
    Rubber = CFrame.new(-24.999, 1.872, 1.98),
    Rock = CFrame.new(-24.99, 1.862, 6.47),
    Glass = CFrame.new(-24.190, 1.823, 10.986),
}

-- Hang the arm from the swivel on a motor, in place of the physics hinge, so that it moves with the
-- swivel and clients can animate it.  The motor's X axis is the hinge, turned so that a positive
-- angle raises the cup.
local function mountArm(platform: Model): Motor6D
    local swivel = platform.Catapult.Swivel
    local armature = swivel.Armature
    local pivot = swivel.Att_Swivel_Armature.WorldPosition
    local axis = swivel.Att_Swivel_Armature.WorldAxis
    local reach = armature.Att_Reload.WorldPosition - pivot
    if axis:Cross(reach).Y < 0 then
        axis = -axis
    end
    local hinge = CFrame.fromMatrix(pivot, axis, axis:Cross(reach).Unit)

    platform.Constraints.LauncherHinge:Destroy()

    local motor = Instance.new("Motor6D")
    motor.Name = "ArmMotor"
    motor.Part0 = swivel
    motor.Part1 = armature
    motor.C0 = swivel.CFrame:ToObjectSpace(hinge)
    motor.C1 = armature.CFrame:ToObjectSpace(hinge)
    motor.Parent = swivel
    return motor
end

-- Tell clients where a thrown ball is after each physics step, until it goes away.  This reaches them
-- sooner than replication does, so they can draw it in step with what it hits.
local function reportFlight(ball: BasePart)
    local connection: RBXScriptConnection
    connection = RunService.PostSimulation:Connect(function()
        if not ball.Parent then
            connection:Disconnect()
            return
        end
        throwStateEvent:FireAllClients(ball, Workspace:GetServerTimeNow(), ball.Position, ball.AssemblyLinearVelocity)
    end)
end

local Catapult = {}
Catapult.__index = Catapult

function Catapult.new(player: Player, cframe: CFrame)
    local self = setmetatable({}, Catapult)

    self.Owner = player

    -- init other stuff here
    self.platform = ServerStorage.CatapultPlatform:Clone()
    self.platform.Spawn.Decal.Transparency = 1
    self.platform:PivotTo(cframe)
    self.armature = self.platform.Catapult.Swivel.Armature
    self.armMotor = mountArm(self.platform)
    self.platform.Parent = Workspace.ActiveCatapultPlatforms

    self.launchButton = self.platform.LaunchButton.button
    self:ConnectOwnerPrompt(self.launchButton.ProximityPrompt, function(...)
        self:Launch(...)
    end)

    self.targetResetButton = self.platform.TargetResetButton.button
    self:ConnectOwnerPrompt(self.targetResetButton.ProximityPrompt, function(...)
        targetPlatformResetEvent:Fire(...)
    end)

    -- only the owner may aim the catapult
    local swivelDetector = self.platform.Catapult.Swivel.DragDetector_Swivel
    self.swivelDetector = swivelDetector
    swivelDetector.PermissionPolicy = Enum.DragDetectorPermissionPolicy.Scriptable
    swivelDetector:SetPermissionPolicyFunction(function(dragger: Player)
        return dragger == self.Owner
    end)

    self.reloadAttachment = self.platform.Catapult.Swivel.Armature.Att_Reload

    -- Init, connect triggers, and alias power parts
    self.power = POWER_INITIAL_VALUE
    self.springTensionButton = self.platform.SpringTensionButton
    self.tensionIncreaseButton = self.springTensionButton.StrongButton
    self:ConnectOwnerPrompt(self.tensionIncreaseButton.ProximityPrompt, function()
        self:IncreasePower()
    end)
    self.tensionDecreaseButton = self.springTensionButton.WeakButton
    self:ConnectOwnerPrompt(self.tensionDecreaseButton.ProximityPrompt, function()
        self:DecreasePower()
    end)
    self.powerLabel = self.springTensionButton.Console.SurfaceGui.Frame.PowerLabel

    -- Init, connect triggers, and alias release angle parts
    self.releaseAngle = RELEASE_ANGLE_INITIAL_VALUE
    self.angleButton = self.platform.AngleButton
    self.angleIncreaseButton = self.angleButton.HigherButton
    self:ConnectOwnerPrompt(self.angleIncreaseButton.ProximityPrompt, function()
        self:IncreaseReleaseAngle()
    end)
    self.angleDecreaseButton = self.angleButton.LowerButton
    self:ConnectOwnerPrompt(self.angleDecreaseButton.ProximityPrompt, function()
        self:DecreaseReleaseAngle()
    end)
    self.releaseAngleLabel = self.angleButton.Console.SurfaceGui.Frame.AngleLabel

    -- Other data
    self.payload = nil
    -- the projectile being thrown, until the arm is at rest again
    self.thrown = nil
    self.lastThrow = nil :: ThrowPath.Throw?
    self.launchAttempts = 0

    -- disable launch prompt as a ball has not been loaded
    self:EnableLaunchPrompt(false)

    -- Create template balls
    self.projectiles = {} :: { [string]: Projectile.Type }
    for material, projectileCFrame in PROJECTILES do
        local derivedCFrame = cframe * projectileCFrame
        self.projectiles[material] = Projectile.new(material, true, derivedCFrame)
        self.projectiles[material]:SetParent(self.platform)
        self.projectiles[material]:SetTrigger(function(projectile: Projectile.Type, player_: Player)
            self:Load(projectile, player_)
        end)
    end

    return self
end

function Catapult:GetSpawn(): Instance
    return self.platform.Spawn
end

-- Everyone can trigger a ProximityPrompt, so ignore all but the owner
function Catapult:ConnectOwnerPrompt(prompt: ProximityPrompt, action: (Player) -> ())
    prompt.Triggered:Connect(function(player: Player)
        if player == self.Owner then
            action(player)
        end
    end)
end

function Catapult:EnableLaunchPrompt(isEnabled: boolean)
    self.launchButton.ProximityPrompt.Enabled = isEnabled
end

function Catapult:Unload()
    if not self.payload then
        return
    end
    self.payload:Destroy()
    self.payload = nil

    self:EnableLaunchPrompt(false)
    for _, projectileTemplate in self.projectiles do
        projectileTemplate:EnableTrigger()
    end

    catapultUnloadEvent:Fire()
end

function Catapult:Load(projectile: Projectile.Type, player: Player)
    if self.payload or self.thrown or player ~= self.Owner then
        return
    end

    local function unloadFn(unloader: Player)
        if unloader == self.Owner then
            self:Unload()
        end
    end

    local cframe = CFrame.new(self.reloadAttachment.WorldPosition)
    self.payload = Projectile.launchable(projectile, cframe, self.armature, unloadFn)

    Workspace.Audio.Load:Play()

    self:EnableLaunchPrompt(true)
    for _, projectileTemplate in self.projectiles do
        projectileTemplate:DisableTrigger()
    end
end

function Catapult:Launch(player: Player)
    local payload = self.payload
    if not payload then
        return
    end
    self.payload = nil
    self.thrown = payload

    -- disable launch prompt
    self:EnableLaunchPrompt(false)
    payload:DisableTrigger()
    -- the throw is planned for the present aim
    self.swivelDetector.Enabled = false

    local swivel = self.platform.Catapult.Swivel
    local throw = ThrowPath.plan(
        swivel.CFrame * self.armMotor.C0,
        payload.Instance.Position,
        payload.Instance.Mass,
        self.power,
        self.releaseAngle,
        Workspace.Gravity,
        Workspace:GetServerTimeNow() + THROW_LEAD_TIME
    )
    self.lastThrow = throw
    throwEvent:FireAllClients(self.platform, payload.Instance, throw)
    catapultLaunchEvent:Fire(payload, player)
    Workspace.Audio.Launch:Play()

    task.delay(THROW_LEAD_TIME + throw.swingTime, function()
        if not payload.Instance.Parent then
            return
        end
        -- place the ball where it should be by now, as this may run a little late
        local late = math.max(Workspace:GetServerTimeNow() - throw.startTime - throw.swingTime, 0)
        payload:Throw(
            ThrowPath.flightPosition(throw, late),
            throw.velocity - Vector3.yAxis * throw.gravity * late,
            { self.armature, swivel }
        )
        reportFlight(payload.Instance)
        payload:DestroyWhenSpent()
    end)
    task.delay(THROW_LEAD_TIME + throw.cycleTime, function()
        self.thrown = nil
        self.swivelDetector.Enabled = true
        for _, projectileTemplate in self.projectiles do
            projectileTemplate:EnableTrigger()
        end
    end)
end

function Catapult:IncreasePower()
    self:SetPower(self.power + 1)
end

function Catapult:DecreasePower()
    self:SetPower(self.power - 1)
end

function Catapult:SetPower(power: number)
    self.power = math.clamp(power, POWER_MIN, POWER_MAX)
    self.powerLabel.Text = self.power
end

function Catapult:IncreaseReleaseAngle()
    self:SetReleaseAngle(self.releaseAngle + RELEASE_ANGLE_QUANTUM)
end

function Catapult:DecreaseReleaseAngle()
    self:SetReleaseAngle(self.releaseAngle - RELEASE_ANGLE_QUANTUM)
end

function Catapult:SetReleaseAngle(angle: number)
    self.releaseAngle = math.clamp(angle, RELEASE_ANGLE_MIN, RELEASE_ANGLE_MAX)
    self.releaseAngleLabel.Text = self.releaseAngle
end

function Catapult:Destroy()
    if self.payload then
        self.payload:Destroy()
    end
    if self.thrown then
        self.thrown:Destroy()
    end
    self.platform:Destroy()
end

return Catapult

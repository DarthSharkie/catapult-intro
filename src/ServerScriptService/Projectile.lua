local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")

-- studs/s, negligible next to the speed of a launch
local WAKE_SPEED = 2

-- a launched payload is spent once it has stayed below REST_SPEED (studs/s) for REST_TIME (s)
local REST_SPEED = 2
local REST_TIME = 1.5
-- caps the life (s) of a payload which does not settle, such as one rolling across the terrain
local MAX_LIFETIME = 30
local REST_POLL_INTERVAL = 0.25

export type Type = {
    Instance: Instance,
    SetParent: (Instance) -> nil,
    SetTrigger: ((Type, Player) -> nil) -> nil,
    EnableTrigger: () -> nil,
    DisableTrigger: () -> nil,
    Wake: () -> nil,
    DestroyWhenSpent: () -> nil,
    Destroy: () -> nil,
}

local Projectile = {}
Projectile.__index = Projectile

function Projectile.new(material: string, anchored: boolean, position: CFrame)
    local self = setmetatable({}, Projectile)

    local instanceName
    if material:sub(-#"Ball") ~= "Ball" then
        instanceName = material .. "Ball"
        self.material = material
    else
        instanceName = material
        self.material = material:sub(-#"Ball")
    end

    -- Needs parenting once returned
    local template = ServerStorage.Projectiles:FindFirstChild(instanceName)
    self.Instance = template:Clone()
    self.Instance.Anchored = anchored
    self.Instance:PivotTo(position)

    if not self.Instance.ProximityPrompt then
        self.Instance.ProximityPrompt = Instance.new("ProximityPrompt")
    end
    local prompt = self.Instance.ProximityPrompt
    prompt.ActionText = "Load"
    prompt.ObjectText = self.material
    prompt.RequiresLineOfSight = false

    return self
end

function Projectile.clone(projectile: Type)
    local self = setmetatable({}, Projectile)

    self.Instance = projectile.Instance:Clone()

    return self
end

function Projectile:SetParent(parent: Instance)
    self.Instance.Parent = parent
end

function Projectile:SetTrigger(fn: (Type, Player) -> nil)
    self.Instance.ProximityPrompt.Triggered:Connect(function(player: Player)
        fn(self, player)
    end)
end

function Projectile:EnableTrigger()
    self.Instance.ProximityPrompt.Enabled = true
end

function Projectile:DisableTrigger()
    self.Instance.ProximityPrompt.Enabled = false
end

function Projectile.launchable(projectile: Type, cframe: CFrame, unloadFn): Type
    local p = Projectile.clone(projectile)
    p.Instance.Anchored = false
    p.Instance:PivotTo(cframe)
    local prompt = p.Instance.ProximityPrompt
    prompt.ActionText = "Unload"
    prompt.KeyboardKeyCode = "U"
    prompt.Triggered:Connect(unloadFn)

    p.Instance.Parent = Workspace.ActiveProjectiles
    -- same owner as the catapult arm which throws it
    p.Instance:SetNetworkOwner(nil)
    return p
end

-- A payload resting on the catapult arm falls asleep, and then holds the arm still even once
-- the motor releases it.  A small impulse wakes the payload.
function Projectile:Wake()
    self.Instance:ApplyImpulse(Vector3.yAxis * self.Instance.AssemblyMass * WAKE_SPEED)
end

function Projectile:DestroyWhenSpent()
    task.spawn(function()
        local age, rest = 0, 0
        -- the Parent is lost if the payload falls out of the world
        while self.Instance.Parent and age < MAX_LIFETIME and rest < REST_TIME do
            local elapsed = task.wait(REST_POLL_INTERVAL)
            age += elapsed
            local isStill = self.Instance.AssemblyLinearVelocity.Magnitude < REST_SPEED
            rest = if isStill then rest + elapsed else 0
        end
        self:Destroy()
    end)
end

function Projectile:Destroy()
    self.Instance:Destroy()
end

return Projectile

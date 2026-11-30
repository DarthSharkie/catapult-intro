local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")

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
    Throw: (Vector3, Vector3, { BasePart }) -> nil,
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

-- A copy of the projectile, welded to the carrier until released so that it moves with it
function Projectile.launchable(projectile: Type, cframe: CFrame, carrier: BasePart, unloadFn): Type
    local p = Projectile.clone(projectile)
    p.Instance.Anchored = false
    p.Instance:PivotTo(cframe)
    local prompt = p.Instance.ProximityPrompt
    prompt.ActionText = "Unload"
    prompt.KeyboardKeyCode = "U"
    prompt.Triggered:Connect(unloadFn)

    p.Instance.Parent = Workspace.ActiveProjectiles

    p.weld = Instance.new("WeldConstraint")
    p.weld.Part0 = carrier
    p.weld.Part1 = p.Instance
    p.weld.Parent = p.Instance
    return p
end

-- Free the projectile from its carrier and send it flying from position.  It passes through the
-- parts to avoid, which belong to whatever threw it.
function Projectile:Throw(position: Vector3, velocity: Vector3, avoid: { BasePart })
    local ball = self.Instance
    self.weld:Destroy()
    for _, part in avoid do
        local noCollision = Instance.new("NoCollisionConstraint")
        noCollision.Part0 = ball
        noCollision.Part1 = part
        noCollision.Parent = ball
    end
    -- air resistance would take it off the path which the clients draw
    ball.EnableFluidForces = false
    ball.CFrame = CFrame.new(position)
    -- the server decides what the projectile hits
    ball:SetNetworkOwner(nil)
    ball.AssemblyAngularVelocity = Vector3.zero
    ball.AssemblyLinearVelocity = velocity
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

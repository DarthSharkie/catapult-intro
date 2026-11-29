-- Services
local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ServerScriptService = game:GetService("ServerScriptService")

-- Events
local catapultLaunchEvent = ServerScriptService:WaitForChild("CatapultLaunchEvent")

-- local data
local playerRecords: { [number]: PlayerRecord } = {}
local blocksDestroyedValues: { [number]: IntValue } = {}
local shotsFiredValues: { [number]: IntValue } = {}
-- only true once a player's stored record has been read successfully
local canSave: { [number]: boolean } = {}

-- Only a published experience has data stores, and Studio logs an error for asking without one,
-- even inside a pcall.  Without a store, stats last only for the session.
local hasDataStore, PlayerData = false, nil :: any
if game.GameId == 0 then
    warn("Unpublished place, stats will not be saved")
else
    hasDataStore, PlayerData = pcall(function()
        return DataStoreService:GetDataStore("PlayerData")
    end)
    if not hasDataStore then
        warn("DataStore unavailable, stats will not be saved: " .. tostring(PlayerData))
    end
end

type PlayerRecord = {
    shotsFired: number,
    blocksDestroyed: number,
}

local function newPlayerRecord(): PlayerRecord
    return {
        shotsFired = 0,
        blocksDestroyed = 0,
    }
end

local LeaderboardService = {}

local function LoadData(player: Player): (boolean, any)
    if not hasDataStore then
        return false, nil
    end
    local success: boolean, result: any = pcall(function()
        return PlayerData:GetAsync(player.UserId)
    end)
    if not success then
        warn(result)
    end
    return success, result
end

local function SaveData(player: Player): boolean
    -- Never overwrite stored stats with the blank record used when loading fails
    if not canSave[player.UserId] then
        return false
    end
    local success: boolean, result: any = pcall(function()
        PlayerData:SetAsync(player.UserId, playerRecords[player.UserId])
    end)
    if not success then
        warn(result)
    end
    return success
end

function LeaderboardService.addPlayer(player: Player)
    canSave[player.UserId] = nil
    local success: boolean, result: any = LoadData(player)
    local playerRecord: PlayerRecord = success and result :: PlayerRecord or newPlayerRecord()
    playerRecords[player.UserId] = playerRecord
    canSave[player.UserId] = success

    local stats = player:FindFirstChild("leaderstats")
    if not stats then
        stats = Instance.new("Folder")
        stats.Name = "leaderstats"
        stats.Parent = player
    end

    local shotsFired = stats:FindFirstChild("ShotsFired")
    if not shotsFired then
        shotsFired = Instance.new("IntValue")
        shotsFired.Parent = stats
        shotsFired.Name = "Fired"
        shotsFired.Value = playerRecord.shotsFired
    end

    local blocksDestroyed = stats:FindFirstChild("BlocksDestroyed")
    if not blocksDestroyed then
        blocksDestroyed = Instance.new("IntValue")
        blocksDestroyed.Parent = stats
        blocksDestroyed.Name = "Destroyed"
        blocksDestroyed.Value = playerRecord.blocksDestroyed
    end

    shotsFiredValues[player.UserId] = shotsFired
    blocksDestroyedValues[player.UserId] = blocksDestroyed
end

function LeaderboardService.removePlayer(player: Player)
    -- Don't remove from the table in case of failure; let OnClose try again
    SaveData(player)

    blocksDestroyedValues[player.UserId] = nil
    shotsFiredValues[player.UserId] = nil
end

local function onCatapultLaunch(_payload, player: Player)
    -- stats may still be loading
    if not shotsFiredValues[player.UserId] then
        return
    end
    shotsFiredValues[player.UserId].Value += 1
    playerRecords[player.UserId].shotsFired += 1
end

function LeaderboardService.BlocksDestroyed(player: Player, count: number)
    -- stats may still be loading
    if not blocksDestroyedValues[player.UserId] then
        return
    end
    blocksDestroyedValues[player.UserId].Value += count
    playerRecords[player.UserId].blocksDestroyed += count
end

local function OnClose()
    for _, player in Players:GetPlayers() do
        SaveData(player)
    end
end

function LeaderboardService.Init()
    -- Handle value modifications
    catapultLaunchEvent.Event:Connect(onCatapultLaunch)

    game:BindToClose(OnClose)
end

return LeaderboardService

--!strict
-- Server-authoritative cues over one RemoteEvent. Server fires, client draws.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Clean = require(script.Parent.Clean)

local REMOTE_NAME = "CombatKitFxCue"
local STALE_AFTER = 0.5
local SLOT_LIFETIME = 15

export type Payload = {
	caster: Model,
	origin: Vector3?,
	cf: CFrame?,
	target: Model?,
	charge: number?,
	seed: number,
	t: number,
	cueRadius: number?,
}

type Handler = (payload: Payload, scope: Clean.Scope) -> ()

local Cue = {}
local isServer = RunService:IsServer()
local defaultRadius = 300
local remote: RemoteEvent? = nil

local handlers: { [string]: { Handler } } = {}
local slots: { [any]: { [number]: Clean.Scope } } = setmetatable({}, { __mode = "k" }) :: any

local function key(moveId: string, cueId: string): string
	return moveId .. "/" .. cueId
end

-- Client effect slot keyed by caster + seed (never a global counter). Shared by all cues of one cast.
function Cue.slot(payload: Payload): Clean.Scope
	local caster: any = payload.caster or "_none"
	local perCaster = slots[caster]
	if not perCaster then
		perCaster = {}
		slots[caster] = perCaster
	end
	local seed = payload.seed
	local scope = perCaster[seed]
	if scope and not scope:isDone() then
		return scope
	end
	local fresh = Clean.scope()
	perCaster[seed] = fresh
	task.delay(SLOT_LIFETIME, function()
		fresh:done()
		if perCaster[seed] == fresh then
			perCaster[seed] = nil
		end
	end)
	return fresh
end

function Cue.endSlot(payload: Payload)
	local perCaster = slots[payload.caster or "_none" :: any]
	local scope = perCaster and perCaster[payload.seed]
	if scope then
		scope:done()
		perCaster[payload.seed] = nil
	end
end

local function dispatch(moveId: string, cueId: string, payload: any)
	if type(payload) ~= "table" or type(payload.t) ~= "number" or type(payload.seed) ~= "number" then
		return
	end
	if workspace:GetServerTimeNow() - payload.t > STALE_AFTER then
		return
	end
	local list = handlers[key(moveId, cueId)]
	if not list or #list == 0 then
		return
	end
	local scope = Cue.slot(payload)
	for _, h in table.clone(list) do
		task.spawn(function()
			local ok, err = pcall(h, payload, scope)
			if not ok then
				warn(("[CombatKitFx] handler %s/%s failed: %s"):format(moveId, cueId, tostring(err)))
			end
		end)
	end
end

if isServer then
	local existing = ReplicatedStorage:FindFirstChild(REMOTE_NAME)
	if existing and existing:IsA("RemoteEvent") then
		remote = existing
	else
		local r = Instance.new("RemoteEvent")
		r.Name = REMOTE_NAME
		r.Parent = ReplicatedStorage
		remote = r
	end
else
	task.spawn(function()
		local r = ReplicatedStorage:WaitForChild(REMOTE_NAME) :: RemoteEvent
		remote = r
		r.OnClientEvent:Connect(dispatch)
	end)
end

function Cue.setDefaultRadius(r: number)
	defaultRadius = r
end

local function build(payload: Payload): Payload
	local p: any = table.clone(payload)
	p.seed = p.seed or math.random(1, 2147483647)
	p.t = workspace:GetServerTimeNow()
	if not p.origin then
		if p.cf then
			p.origin = (p.cf :: CFrame).Position
		elseif p.caster and p.caster.PrimaryPart then
			p.origin = p.caster.PrimaryPart.Position
		end
	end
	return p
end

-- To all clients within radius of payload.origin (payload.cueRadius, default 300), plus the caster's own player.
function Cue.fire(moveId: string, cueId: string, payload: Payload)
	assert(isServer, "Cue.fire is server only")
	local r = remote :: RemoteEvent
	local p = build(payload)
	local radius = p.cueRadius or defaultRadius
	local owner = if p.caster then Players:GetPlayerFromCharacter(p.caster) else nil
	for _, plr in Players:GetPlayers() do
		local send = plr == owner
		if not send then
			local root = plr.Character and plr.Character:FindFirstChild("HumanoidRootPart")
			if root and root:IsA("BasePart") then
				send = p.origin == nil or (root.Position - p.origin).Magnitude <= radius
			end
		end
		if send then
			r:FireClient(plr, moveId, cueId, p)
		end
	end
end

function Cue.fireTo(player: Player, moveId: string, cueId: string, payload: Payload)
	assert(isServer, "Cue.fireTo is server only")
	;(remote :: RemoteEvent):FireClient(player, moveId, cueId, build(payload))
end

-- Client: register a bespoke effect. handler(payload, scope); returns a disconnect function.
function Cue.on(moveId: string, cueId: string, handler: Handler): () -> ()
	local k = key(moveId, cueId)
	local list = handlers[k]
	if not list then
		list = {}
		handlers[k] = list
	end
	table.insert(list, handler)
	return function()
		local i = table.find(list, handler)
		if i then
			table.remove(list, i)
		end
	end
end

return Cue

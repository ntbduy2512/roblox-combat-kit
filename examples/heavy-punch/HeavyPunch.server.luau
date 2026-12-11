--!strict
-- Worked example: server side of the heavy punch. Server authoritative: it owns timing, hits and cues.
-- Paths come from the game profile; the defaults below match a blank place with the kit installed.
-- Spec: examples/heavy-punch/heavy_punch.spec.json, stored as a StringValue named "heavy_punch" in SPEC_FOLDER.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local HttpService = game:GetService("HttpService")

local PROFILE = {
	specFolder = ReplicatedStorage:WaitForChild("CombatKitSpecs"),
	enemyFolder = workspace:WaitForChild("Enemies"), -- overlap query is limited to this folder
	requestRemote = "CombatKitMove", -- RemoteEvent the client fires on key press
}

local CombatKitFx = require(ReplicatedStorage:WaitForChild("CombatKitFx"))
local Cue = CombatKitFx.Cue

local spec = HttpService:JSONDecode((PROFILE.specFolder:WaitForChild("heavy_punch") :: StringValue).Value)
local FPS: number = spec.fps
local function sec(frame: number): number
	return frame / FPS
end

local ANIM = spec.animations[1]
local TOTAL = sec(ANIM.frames)
local WIN_FROM, WIN_TO = sec(spec.hitbox.window[1]), sec(spec.hitbox.window[2] + 1) -- window is inclusive
local HIT_SIZE = Vector3.new(spec.hitbox.size[1], spec.hitbox.size[2], spec.hitbox.size[3])
local HIT_OFFSET = CFrame.new(spec.hitbox.offset[1], spec.hitbox.offset[2], spec.hitbox.offset[3])
local DAMAGE: number = spec.damage.max
local KNOCKBACK: number = spec.damage.knockback
local COOLDOWN: number = spec.input.cooldownSec

local remote = ReplicatedStorage:FindFirstChild(PROFILE.requestRemote) :: RemoteEvent?
if not remote then
	local r = Instance.new("RemoteEvent")
	r.Name = PROFILE.requestRemote
	r.Parent = ReplicatedStorage
	remote = r
end

local busyUntil: { [Player]: number } = {}
local readyAt: { [Player]: number } = {}

local overlap = OverlapParams.new()
overlap.FilterType = Enum.RaycastFilterType.Include
overlap.FilterDescendantsInstances = { PROFILE.enemyFolder }

local function cuePayload(char: Model, seed: number, extra: { [string]: any }?)
	local root = char:FindFirstChild("HumanoidRootPart") :: BasePart
	local p = { caster = char, origin = root.Position, cf = root.CFrame, seed = seed, t = workspace:GetServerTimeNow() }
	if extra then
		for k, v in extra do
			p[k] = v
		end
	end
	return p
end

local function applyHit(attacker: Player, char: Model, victim: Model, seed: number)
	local hum = victim:FindFirstChildOfClass("Humanoid")
	local vRoot = victim:FindFirstChild("HumanoidRootPart") :: BasePart?
	local root = char:FindFirstChild("HumanoidRootPart") :: BasePart
	if not hum or hum.Health <= 0 or not vRoot then
		return
	end
	-- Read by StudioCritics.damageLog; set BEFORE damage.
	hum:SetAttribute("CKLastAttacker", attacker.Name)
	hum:SetAttribute("CKCharge", 0)
	hum:TakeDamage(DAMAGE)
	-- Knockback by server velocity, never on anchored roots.
	if not vRoot.Anchored then
		local dir = (vRoot.Position - root.Position) * Vector3.new(1, 0, 1)
		dir = if dir.Magnitude > 1e-3 then dir.Unit else root.CFrame.LookVector
		vRoot.AssemblyLinearVelocity = dir * KNOCKBACK + Vector3.new(0, 8, 0)
	end
	Cue.fire("heavy_punch", "hit_shock", cuePayload(char, seed, { target = victim, origin = vRoot.Position }))
end

local function run(player: Player, char: Model)
	local seed = math.random(1, 2 ^ 30)
	local root = char:FindFirstChild("HumanoidRootPart") :: BasePart
	local t0 = os.clock()
	local hitOnce: { [Model]: boolean } = {}
	local firedImpact, firedGlint = false, false
	local conn: RBXScriptConnection
	conn = RunService.Heartbeat:Connect(function()
		local t = os.clock() - t0
		if not char.Parent or t >= TOTAL then
			conn:Disconnect()
			return
		end
		-- Cues fire from the server timeline (markers on the client are cosmetic only).
		if not firedGlint and t >= sec(ANIM.markers[1].frame) then
			firedGlint = true
			Cue.fire("heavy_punch", "windup_glint", cuePayload(char, seed))
		end
		if not firedImpact and t >= sec(spec.impactFrame.frame) then
			firedImpact = true
			Cue.fire("heavy_punch", "impact_burst", cuePayload(char, seed))
		end
		if t >= WIN_FROM and t < WIN_TO then
			for _, part in workspace:GetPartBoundsInBox(root.CFrame * HIT_OFFSET, HIT_SIZE, overlap) do
				local model = part:FindFirstAncestorOfClass("Model")
				if model and model ~= char and not hitOnce[model] and model:FindFirstChildOfClass("Humanoid") then
					hitOnce[model] = true -- one hit per target per move
					applyHit(player, char, model, seed)
				end
			end
		end
	end)
end

remote.OnServerEvent:Connect(function(player: Player, moveId: unknown)
	-- Validation order: type, state, (stamina: game-specific), cooldown, rate.
	if moveId ~= "heavy_punch" then
		return
	end
	local char = player.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not char or not hum or hum.Health <= 0 then
		return
	end
	local now = os.clock()
	if (busyUntil[player] or 0) > now or (readyAt[player] or 0) > now then
		return
	end
	busyUntil[player] = now + TOTAL
	readyAt[player] = now + COOLDOWN
	run(player, char)
end)

Players.PlayerRemoving:Connect(function(p)
	busyUntil[p] = nil
	readyAt[p] = nil
end)

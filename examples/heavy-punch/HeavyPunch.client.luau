--!strict
-- Worked example: client side. Plays the clip on press (prediction), never reports hits.
-- Effects are bespoke per move, built on CombatKitFx blocks. One scope per cast (Cue.slot via handler arg).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local HttpService = game:GetService("HttpService")

local CombatKitFx = require(ReplicatedStorage:WaitForChild("CombatKitFx"))
local Cue, Attach, Fx = CombatKitFx.Cue, CombatKitFx.Attach, CombatKitFx.Fx

local spec = HttpService:JSONDecode((ReplicatedStorage:WaitForChild("CombatKitSpecs"):WaitForChild("heavy_punch") :: StringValue).Value)
local remote = ReplicatedStorage:WaitForChild("CombatKitMove") :: RemoteEvent
-- Animation asset: the bake lands in the profile's animation folder; publish it and put the id here.
local ANIM_ID = "rbxassetid://0"

-- Style tokens from the spec palette: opaque core, bright edge, soft glow (core transparency <= 0.1).
Fx.setStyle({
	core = { color = Color3.fromHex(spec.style.palette[1]), transparency = 0, material = Enum.Material.Neon },
	edge = { color = Color3.fromHex(spec.style.palette[2]), transparency = 0, material = Enum.Material.Neon },
	glow = { color = Color3.fromHex(spec.style.palette[2]), transparency = 0.6, material = Enum.Material.Neon, light = true },
})

local function cueSpec(id: string)
	for _, c in spec.vfxCues do
		if c.id == id then
			return c
		end
	end
	error("missing cue " .. id)
end

-- Input + prediction ---------------------------------------------------------
local track: AnimationTrack?
local function loadTrack(char: Model)
	local animator = char:WaitForChild("Humanoid"):WaitForChild("Animator") :: Animator
	local a = Instance.new("Animation")
	a.AnimationId = ANIM_ID
	if ANIM_ID == "rbxassetid://0" then
		-- Not published yet: play the baked KeyframeSequence directly (works in Studio tests only).
		local kfs = ReplicatedStorage:WaitForChild("CombatKitAnimations"):WaitForChild("heavy_punch_main") :: KeyframeSequence
		a.AnimationId = game:GetService("KeyframeSequenceProvider"):RegisterKeyframeSequence(kfs)
	end
	track = animator:LoadAnimation(a)
	track.Priority = Enum.AnimationPriority[spec.animations[1].priority]
end
if Players.LocalPlayer.Character then
	loadTrack(Players.LocalPlayer.Character)
end
Players.LocalPlayer.CharacterAdded:Connect(loadTrack)

local nextPress = 0
UserInputService.InputBegan:Connect(function(input, processed)
	if processed or input.KeyCode ~= Enum.KeyCode[spec.input.key] then
		return
	end
	if os.clock() < nextPress then
		return
	end
	nextPress = os.clock() + spec.input.cooldownSec
	if track then
		track:Play(0.06) -- fade 0.05-0.08 s into attacks
	end
	remote:FireServer("heavy_punch")
end)

-- Effects --------------------------------------------------------------------
Cue.on("heavy_punch", "windup_glint", function(payload, scope)
	local c = cueSpec("windup_glint")
	local att = Attach.get(payload.caster, c.attach)
	if not att then
		return
	end
	Fx.flash(scope, att.WorldCFrame, { size = c.params.size, time = c.lifetimeSec })
end)

Cue.on("heavy_punch", "impact_burst", function(payload, scope)
	local c = cueSpec("impact_burst")
	local att = Attach.get(payload.caster, c.attach)
	if not att then
		return
	end
	local hand = att.WorldCFrame
	-- Soft flash, not an opaque ball; ONE ring (stacked rings read as a pale oval).
	-- Shards spray forward along the punch, in a moderate cone.
	Fx.flash(scope, hand, { size = 2, time = 0.12 })
	local fwd = if payload.cf then (payload.cf :: CFrame).LookVector else hand.LookVector
	Fx.shatter(scope, hand * CFrame.new(0, 0, -0.5), { count = c.params.shards, speed = 28, life = 0.5, dir = fwd, spread = 0.5 })
	local origin = payload.origin
	if origin then
		local gp = Attach.ground(origin, { payload.caster })
		if gp then
			Fx.ring(scope, CFrame.new(gp), { r0 = 0.8, r1 = c.params.ringRadius, time = 0.35 })
		end
	end
end)

Cue.on("heavy_punch", "hit_shock", function(payload, scope)
	local c = cueSpec("hit_shock")
	local origin = payload.origin
	if origin then
		Fx.pop(scope, CFrame.new(origin), { s0 = 0.5, s1 = c.params.ringRadius, time = 0.18 })
	end
	-- Hit-stop is client-only: pause the attacker's track briefly (heavy 0.08-0.12 s).
	if payload.caster == Players.LocalPlayer.Character and track and track.IsPlaying then
		track:AdjustSpeed(0)
		task.delay(0.1, function()
			if track then
				track:AdjustSpeed(1)
			end
		end)
	end
end)

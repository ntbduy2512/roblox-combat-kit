--!strict
-- CombatKitFx entry. Server authoritative: server fires cues, clients draw.
local Clean = require(script.Clean)
local Attach = require(script.Attach)
local Pool = require(script.Pool)
local Cue = require(script.Cue)
local Fx = require(script.Fx)

return {
	Cue = Cue,
	Attach = Attach,
	Pool = Pool,
	Clean = Clean,
	Fx = Fx,
}

--!strict
-- Character attachment points for R15 and R6, plus ground raycast.

export type Point = "RightHand" | "LeftHand" | "Root" | "Head" | "Torso" | "Feet" | "RightFoot" | "LeftFoot"

type Spec = { part: string, bottom: boolean, feet: boolean? }

local R15: { [string]: Spec } = {
	RightHand = { part = "RightHand", bottom = false },
	LeftHand = { part = "LeftHand", bottom = false },
	Root = { part = "HumanoidRootPart", bottom = false },
	Head = { part = "Head", bottom = false },
	Torso = { part = "UpperTorso", bottom = false },
	Feet = { part = "HumanoidRootPart", bottom = false, feet = true },
	RightFoot = { part = "RightFoot", bottom = true },
	LeftFoot = { part = "LeftFoot", bottom = true },
}

local R6: { [string]: Spec } = {
	RightHand = { part = "Right Arm", bottom = true },
	LeftHand = { part = "Left Arm", bottom = true },
	Root = { part = "HumanoidRootPart", bottom = false },
	Head = { part = "Head", bottom = false },
	Torso = { part = "Torso", bottom = false },
	Feet = { part = "HumanoidRootPart", bottom = false, feet = true },
	RightFoot = { part = "Right Leg", bottom = true },
	LeftFoot = { part = "Left Leg", bottom = true },
}

local cache: { [Model]: { [string]: Attachment } } = setmetatable({}, { __mode = "k" }) :: any

local Attach = {}

local function isR15(character: Model): boolean
	local hum = character:FindFirstChildOfClass("Humanoid")
	if hum then
		return hum.RigType == Enum.HumanoidRigType.R15
	end
	return character:FindFirstChild("UpperTorso") ~= nil
end

local function feetOffset(character: Model, root: BasePart, r15: boolean): Vector3
	if r15 then
		local hum = character:FindFirstChildOfClass("Humanoid")
		local hip = if hum then hum.HipHeight else 2
		return Vector3.new(0, -(hip + root.Size.Y / 2), 0)
	end
	local leg = character:FindFirstChild("Left Leg")
	local legH = if leg and leg:IsA("BasePart") then leg.Size.Y else 2
	return Vector3.new(0, -(root.Size.Y / 2 + legH), 0)
end

function Attach.get(character: Model, point: Point): Attachment?
	local perChar = cache[character]
	if not perChar then
		perChar = {}
		cache[character] = perChar
	end
	local map: any = perChar
	local cached = map[point]
	if cached and cached.Parent then
		return cached
	end

	local r15 = isR15(character)
	local spec = (if r15 then R15 else R6)[point]
	if not spec then
		warn("[CombatKitFx] unknown attach point: " .. tostring(point))
		return nil
	end
	local part = character:FindFirstChild(spec.part)
	if not part or not part:IsA("BasePart") then
		return nil
	end

	local name = "CK_" .. point
	local att = part:FindFirstChild(name)
	if not att or not att:IsA("Attachment") then
		local a = Instance.new("Attachment")
		a.Name = name
		if spec.feet then
			a.Position = feetOffset(character, part, r15)
		elseif spec.bottom then
			a.Position = Vector3.new(0, -part.Size.Y / 2, 0)
		end
		a.Parent = part
		att = a
	end
	map[point] = att
	return att :: Attachment
end

-- Ground hit position + normal, raycast down 20 studs from the real cast origin.
function Attach.ground(origin: Vector3, ignore: { Instance }): (Vector3?, Vector3?)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	params.IgnoreWater = true
	local hit = workspace:Raycast(origin, Vector3.new(0, -20, 0), params)
	if hit then
		return hit.Position, hit.Normal
	end
	return nil
end

return Attach

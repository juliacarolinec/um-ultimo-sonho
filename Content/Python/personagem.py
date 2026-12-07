import unreal as u

from personagem_mapas import TAG, frame_path

class CharacterVisual:
    def __init__(self, ratio):
        self.ratio = ratio
        self.frames = tuple(tuple(u.load_asset(frame_path(row,column)) for column in range(4)) for row in range(4))
        self.reset()

    def reset(self):
        self.actor = None
        self.component = None
        self.direction = 0
        self.elapsed = 0.0
        self.previous_frame = None
        self.scale = 1.0

    def bind(self, world, player):
        self.reset()
        actors = u.GameplayStatics.get_all_actors_with_tag(world,TAG)
        if not actors or not all(frame for row in self.frames for frame in row):
            return
        self.actor = actors[0]
        self.component = self.actor.get_component_by_class(u.PaperSpriteComponent)
        self.component.set_mobility(u.ComponentMobility.MOVABLE)
        self.scale = self.actor.get_actor_scale3d().z
        player.static_mesh_component.set_visibility(False)
        self.update(player,0)

    def update(self, player, dt, dx=0, dz=0, lying=False, comando=None):
        if self.actor is None:
            return
        moving = abs(dx) + abs(dz) > .001
        horizontal, vertical = comando or (dx, dz)
        if abs(horizontal) + abs(vertical) > .001:
            direction = (
                (2 if horizontal > 0 else 1)
                if abs(horizontal) > abs(vertical)
                else (3 if vertical > 0 else 0)
            )
            if direction != self.direction:
                self.elapsed = 0
            self.direction = direction
        if moving:
            self.elapsed += min(dt,.05)
        else:
            self.elapsed = 0
        frame = (self.direction,int(self.elapsed * 8) % 4)
        if frame != self.previous_frame:
            self.component.set_sprite(self.frames[frame[0]][frame[1]])
            self.previous_frame = frame
        loc = player.get_actor_location()
        self.actor.set_actor_location(u.Vector(loc.x,loc.y+14,loc.z+(10*self.scale-5)/self.ratio),False,True)
        if lying:
            self.actor.set_actor_rotation(u.Rotator(roll=90),True)




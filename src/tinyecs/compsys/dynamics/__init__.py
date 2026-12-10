from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from math import copysign

import glm
import tinyecs as ecs

from aenum import extend_enum
from glm import vec2
from pgcooldown import LerpThing
from tinyecs import EntityID
from tinyecs.compsys import Comp

extend_enum(Comp, 'AIM_AT')
extend_enum(Comp, 'ALIGN_MOMENTUM')
extend_enum(Comp, 'ALIGN_WITH')
extend_enum(Comp, 'ANCHOR')
extend_enum(Comp, 'FRICTION')
extend_enum(Comp, 'LERP_ALPHA')
extend_enum(Comp, 'LERP_ANGLE')
extend_enum(Comp, 'LERP_MOMENTUM')
extend_enum(Comp, 'LERP_POSITION')
extend_enum(Comp, 'LERP_SCALE')
extend_enum(Comp, 'MOMENTUM')
extend_enum(Comp, 'PRSA')
extend_enum(Comp, 'TRACK_DIRECT')
extend_enum(Comp, 'TRACK_PROPNAV')

use_radians = False


@dataclass
class Anchor:
    """A component to position one entity relative to another.

    :param parent: The entity ID of the entity to hook on
    :param offset: The offset relative to the parent

    """

    parent: EntityID
    offset: vec2


@dataclass
class LerpPosition:
    """A component for a timed move between two points.

    :param start: The start position
    :param direction: A normalized direction vector
    :param progress: A LerpThing to track the distance over time

    """

    start: vec2
    direction: vec2
    progress: LerpThing


class PRSA:
    """Rotation, Scale, Alpha, Position in one container

    :param pos: Position vector
    :param rotation: rotation angle
    :param scale: scaling factor
    :param alpha: transparency value

    The PRSA is unit agnostic. It just holds the most common values to
    transfer an object.  The units these values represent are a decision of
    the developer, the game world, and the systems that make use of these
    values.

    There's an additional ``offset`` value, a ``glm.vec2`` which can be used
    by components that apply e.g. jitter to a position.

    If multiple systems make use of ``offset``, they should add to it instead
    of overwriting any existing value.  In that case, use
    ``sys_reset_prsa_offset`` to set it to zero at the beginning of the frame.

    """

    pos: vec2
    rotation: float
    scale: float
    alpha: float

    def __init__(self, pos: vec2, rotation: float = 0, scale: Sequence | float = 1, alpha: float = 255) -> None:
        self.pos = vec2(pos) if pos is not None else vec2()
        self.rotation = rotation
        self.scale = scale
        self.alpha = alpha
        self.offset = vec2()

    def __iter__(self) -> Iterator[object]:
        yield self.pos
        yield self.rotation
        yield self.scale
        yield self.alpha

    def __repr__(self) -> str:
        return f'PRSA(pos={self.pos}, rotation={self.rotation}, scale={self.scale}, alpha={self.alpha})'


@dataclass
class TrackDirect:
    """Configuration data for direct tracking

    :param target: EntityID of the target to track
    :param splash_radius: Distance at which the target is considered caught

    """

    target: EntityID
    splash_radius: float = 0


@dataclass
class TrackPropNav:
    """Configuration data for proportional navigation tracking

    :param target: EntityID of the target to track
    :param allowed_angle: The turn rate limit in angle over one second
    :param splash_radius: Distance at which the target is considered caught

    .. note:: Developers are free to decide if they prefer degrees or radians
        for the project.  To cope with this, ``glm.dynamics.use_radians``
        should be set appropriately, so all systems know which type of angle
        they deal

    """

    target: EntityID
    allowed_angle: float = 180
    splash_radius: float = 0
    _prev_los: float | None = field(init=False, default_factory=lambda: None)
    # ^ Internal, line of sight during the previous call.


def angle_from_degrees(angle):
    """Return angle from degrees according to ``use_radians``.

    :param angle: The angle in degrees.
    :returns: The engle in the unit specified by ``use_radians``

    Developers are free to decide if they prefer degrees or radians for the
    project.  To cope with this, ``glm.dynamics.use_radians`` should be set
    appropriately, so all systems know which type of angle they deal with.
    """

    return glm.radians(angle) if use_radians else angle


def angle_from_radians(angle):
    """Return angle from radians according to ``use_radians``.

    :param angle: The angle in radians.
    :returns: The engle in the unit specified by ``use_radians``

    Developers are free to decide if they prefer degrees or radians for the
    project.  To cope with this, ``glm.dynamics.use_radians`` should be set
    appropriately, so all systems know which type of angle they deal with.
    """

    return angle if use_radians else glm.radians(angle)


def angle_to_degrees(angle):
    """Return angle according to ``use_radians`` in degrees.

    :param angle: The angle depending on ``use_radians``
    :returns: The angle in degrees

    .. note:: Developers are free to decide if they prefer degrees or radians
        for the project.  To cope with this, ``glm.dynamics.use_radians``
        should be set appropriately, so all systems know which type of angle
        they deal
    """

    return glm.degrees(angle) if use_radians else angle


def angle_to_radians(angle):
    """Return angle according to ``use_radians`` in radians.

    :param angle: The angle depending on ``use_radians``
    :returns: The angle in radians

    .. note:: Developers are free to decide if they prefer degrees or radians
        for the project.  To cope with this, ``glm.dynamics.use_radians``
        should be set appropriately, so all systems know which type of angle
        they deal
    """

    return angle if use_radians else glm.radians(angle)


def angle_of(v: vec2) -> float:
    """Return the angle of ``v`` in the unit specified by ``use_radians``.

    :param v: The vector in question
    :return: Angle of ``v`` in either degrees or radians, depending on ``use_radians``

    .. note:: Developers are free to decide if they prefer degrees or radians
        for the project.  To cope with this, ``glm.dynamics.use_radians``
        should be set appropriately, so all systems know which type of angle
        they deal
    """

    return angle_from_radians(glm.atan2(v.y, v.x))


def sys_aim_at(eid: EntityID, prsa: PRSA, aim_at: EntityID) -> None:
    """Update prsa.rotation to point towards the target.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param aim_at: The target entity this entity is pointing towards

    """

    pprsa = ecs.comp_of_eid(aim_at, Comp.PRSA)
    delta = pprsa.pos - prsa.pos
    prsa.rotation = angle_of(delta)


def sys_align_momentum(eid: EntityID, prsa: PRSA, momentum: vec2, align_momentum: bool):
    """Align the entity with its own momentum.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param momentum: The momentum of the entity
    :param align_momentum: The marker component to align this entity with its momentum
        The existence of this component alone is sufficient, its value is ignored

    """

    if not momentum: return

    prsa.rotation = angle_of(momentum)


def sys_align_with(eid: EntityID, prsa: PRSA, align_with: EntityID) -> None:
    """Align rotation with rotation of parent.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param align_with: The entity ID with which this entity aligns

    """

    pprsa = ecs.comp_of_eid(align_with, Comp.PRSA)
    prsa.rotation = pprsa.rotation


def sys_anchor(eid: EntityID, prsa: PRSA, anchor: Anchor) -> None:
    """Position the entity relative to its parent.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param anchor: The Anchor component containing the parent entity ID and an
        offset vector

    """

    pprsa = ecs.comp_of_eid(anchor.parent, Comp.PRSA)
    rad = angle_to_radians(pprsa.rotation)
    real_offset = glm.rotate(anchor.offset, rad) * pprsa.scale
    prsa.pos = pprsa.pos + real_offset


def sys_friction(eid: EntityID, momentum: vec2, friction: float, *, dt: float) -> None:
    """Apply friction to the momentum.

    :param eid: The entity ID
    :param momentum: The momentum of the entity
    :param friction: The friction to apply
    :param dt: Deltatime

    FIXME implementation undecided
    """

    if not friction: return
    if not momentum: return

    reduce = (1 - friction * dt)
    momentum *= reduce


def sys_gravity(eid: EntityID, momentum: vec2, gravity: vec2, *, dt: float) -> None:
    """Apply gravity to momentum.

    :param eid: The entity ID
    :param momentum: The momentum of the entity
    :param gravity: The world gravity to apply
    :param dt: Delta time

    """

    momentum += gravity * dt


def sys_lerp_alpha(eid: EntityID, lerp: LerpThing, prsa: PRSA) -> None:
    """Lerp the alpha of the entity.

    :param eid: The entity ID
    :param lerp: A `pgcooldown.LerpThing` for the alpha change.
    :param prsa: The PRSA transform object of the entity

    """

    prsa.alpha = lerp()
    if lerp.finished():
        ecs.remove_component(eid, Comp.LERP_ALPHA)


def sys_lerp_angle(eid: EntityID, lerp: LerpThing, prsa: PRSA) -> None:
    """Lerp the orientation of the entity.

    :param eid: The entity ID
    :param lerp: A `pgcooldown.LerpThing` for the rotation change.
    :param prsa: The PRSA transform object of the entity

    """

    prsa.rotation = lerp()
    if lerp.finished():
        ecs.remove_component(eid, Comp.LERP_ANGLE)


def sys_lerp_momentum(eid: EntityID, lerp: LerpThing, momentum: vec2) -> None:
    """Lerp the momentum magnitude of the entity.

    :param eid: The entity ID
    :param lerp: A `pgcooldown.LerpThing` for the momentum change.
    :param momentum: The momentum of the entity

    """

    momentum.xy = glm.normalize(momentum) * lerp()
    if lerp.finished():
        ecs.remove_component(eid, Comp.LERP_MOMENTUM)


def sys_lerp_position(eid: EntityID, lerp: LerpPosition, prsa: PRSA):
    """Update position based on a LerpPosition object.

    :param eid: The entity ID
    :param lerp: The ``LerpPosition`` object tracking the distance
    :param prsa: The PRSA transform object of the entity

    .. note:: Moving an object with this method conflicts doing it by momentum.
    """

    progress = lerp.progress
    prsa.pos = lerp.start + lerp.direction * progress
    if lerp.progress.finished():
        ecs.remove_component(eid, Comp.LERP_POSITION)


def sys_lerp_scale(eid: EntityID, lerp: LerpThing, prsa: PRSA) -> None:
    """Lerp the scale of the entity.

    :param eid: The entity ID
    :param lerp: A `pgcooldown.LerpThing` for the scale change.
    :param prsa: The PRSA transform object of the entity

    """

    prsa.scale = lerp()
    if lerp.finished():
        ecs.remove_component(eid, Comp.LERP_SCALE)


def sys_momentum(eid: EntityID, prsa: PRSA, momentum: vec2, *, dt: float) -> None:
    """Apply momentum to the PRSA.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param momentum: The momentum of the entity
    :param dt: Delta time

    """

    prsa.pos += momentum * dt


def sys_reset_prsa_offset(eid, prsa):
    """Reset the prsa.offset attribute at the start of a frame

    :param prsa: The PRSA transform object of the entity
    """

    prsa.offset = vec2()


def sys_track_direct(eid: EntityID, prsa: PRSA, momentum: vec2, track: TrackDirect) -> None:
    """Track another target, make the momentum point directly towards it.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param momentum: The momentum of the entity
    :param track: The configuration object for the targeting

    """

    pprsa = ecs.comp_of_eid(track.target, Comp.PRSA)
    delta = pprsa.pos - prsa.pos

    if glm.length(delta) < track.splash_radius:
        ecs.add_component(eid, Comp.IS_KILLED, True)
        return

    rad = glm.atan2(delta.y, delta.x)
    direction = glm.rotate(vec2(1, 0), rad)
    direction *= glm.length(momentum)
    momentum.xy = direction.xy


def sys_track_propnav(eid: EntityID, prsa: PRSA, momentum: vec2, track: TrackPropNav, *, dt: float):
    """Make the entity track another entity by proportional navigation.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param momentum: The momentum of the entity
    :param track: The configuration object for the targeting
    :param dt: Delta time

    """

    position = prsa.pos
    pprsa = ecs.comp_of_eid(track.target, Comp.PRSA)
    target = pprsa.pos

    def normalize(phi):
        return (phi % 360) - 180

    los = target - position
    angle = angle_of(los)
    los_phi = normalize(angle)

    if glm.length(los) < track.splash_radius:
        ecs.add_component(eid, Comp.IS_KILLED, True)
        return

    if track._prev_los is None:
        track._prev_los = los_phi
        return

    delta_phi = normalize(track._prev_los - los_phi)
    if delta_phi == 0:
        return

    track._prev_los = los_phi

    rotation = min(track.allowed_angle * dt, abs(delta_phi))
    rad = angle_to_radians(rotation)
    new_momentum = glm.rotate(momentum, copysign(rad, delta_phi))
    momentum.xy = new_momentum.xy


__all__ = ['Anchor', 'LerpPosition', 'PRSA', 'TrackDirect', 'TrackPropNav',
           'angle_from_degrees', 'angle_from_radians', "angle_of",
           "angle_to_degrees", 'angle_to_radians', 'sys_aim_at',
           'sys_align_momentum', 'sys_align_with', 'sys_anchor',
           'sys_friction', 'sys_gravity', 'sys_lerp_alpha', 'sys_lerp_angle',
           'sys_lerp_momentum', 'sys_lerp_position', 'sys_lerp_scale',
           'sys_momentum', 'sys_reset_prsa_offset', 'sys_track_direct',
           'sys_track_propnav']

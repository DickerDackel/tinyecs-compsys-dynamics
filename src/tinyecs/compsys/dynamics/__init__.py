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

import patternengine_cookbook.globals as G

# New components checklist:
#   - Add Enum for component
#   - Optionally add a component datatype
#   - Add the new system(s) that works on the component
#   - Add components and systems to __all__

extend_enum(Comp, 'AIM_AT')
extend_enum(Comp, 'ALIGN_FORCE')
extend_enum(Comp, 'ALIGN_MOMENTUM')
extend_enum(Comp, 'ALIGN_WITH')
extend_enum(Comp, 'ANCHOR')
extend_enum(Comp, 'ATTRACTOR')
extend_enum(Comp, 'CLAMP_MOMENTUM')
extend_enum(Comp, 'FORCE')
extend_enum(Comp, 'FRICTION')
extend_enum(Comp, 'LERP_ALPHA')
extend_enum(Comp, 'LERP_ANGLE')
extend_enum(Comp, 'LERP_FORCE')
extend_enum(Comp, 'LERP_MOMENTUM')
extend_enum(Comp, 'LERP_POSITION')
extend_enum(Comp, 'LERP_SCALE')
extend_enum(Comp, 'MOMENTUM')
extend_enum(Comp, 'PRSA')
extend_enum(Comp, 'TRACK_DIRECT')
extend_enum(Comp, 'TRACK_PROPNAV')
extend_enum(Comp, 'TURN')

use_radians = False

_ANGLE_DOCSTRING_NOTE = """
.. note::
    Developers are free to decide if they prefer degrees or radians for the
    project.  To cope with this, ``tinyecs.compsys.dynamics.use_radians``
    should be set appropriately, so all systems know which type of angle they
    deal with.
"""


@dataclass
class Anchor:
    """A component to position one entity relative to another.

    :param parent: The entity ID of the entity to hook on
    :param offset: The offset relative to the parent

    """

    parent: EntityID
    offset: vec2


@dataclass
class Attractor:
    """A component for applying force towards an attractor.

    :param attactor: The Entity ID of the attractor
    :param force: The amount of pull towards the attractor
    """

    attractor: EntityID
    force: float


@dataclass
class LerpPosition:
    """A component for a timed move between two points.

    :param anchor: The anchor of the positional lerp
    :param direction: A normalized direction vector
    :param progress: A LerpThing to track the distance over time

    """

    anchor: vec2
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
    f"""Configuration data for proportional navigation tracking

    :param target: EntityID of the target to track
    :param allowed_angle: The turn rate limit in angle over one second
    :param splash_radius: Distance at which the target is considered caught
    :param navigation_constant: (PT)NP's Navigation Constant (default 5)
    :param ppn: Switch from TPN to PPN

    The navigation constant is the tuning value from the proportional
    navigation algorithm.  Usually 3 is considered a good starting point, but
    on a tight pixel graphics screen, I found 5 much more up to the task, so
    that's the chosen default.

    The default is to _True Proportional Navigation_ (TPN) which uses the
    delta of the velocity vectors of missile and target as base.
    Setting `ppn = True` instead uses _Pure Proportional Navigation_ (PPN),
    which just uses the missile's velocity.

    .. note: The default assumes ``max_turn_rate`` is given in degrees and is
        set to 180.  If you prefer radians, see next note and initialize it
        appropriately (with PI).

    {_ANGLE_DOCSTRING_NOTE}
    """

    target: EntityID
    max_turn_rate: float = 180
    splash_radius: float = 0
    navigation_constant: float = 5
    ppn: bool = False

    _target_prev_pos: float | None = field(init=False, default_factory=lambda: None)
    # ^ Saved previous target position to calculate target momentum if it's
    # lacking a momentum component


def angle_from_degrees(angle):
    f"""Return angle from degrees according to ``use_radians``.

    :param angle: The angle in degrees.
    :returns: The engle in the unit specified by ``use_radians``

    {_ANGLE_DOCSTRING_NOTE}
    """

    return glm.radians(angle) if use_radians else angle


def angle_from_radians(angle):
    f"""Return angle from radians according to ``use_radians``.

    :param angle: The angle in radians.
    :returns: The engle in the unit specified by ``use_radians``

    {_ANGLE_DOCSTRING_NOTE}
    """

    return angle if use_radians else glm.degrees(angle)


def angle_to_degrees(angle):
    f"""Return angle according to ``use_radians`` in degrees.

    :param angle: The angle depending on ``use_radians``
    :returns: The angle in degrees

    {_ANGLE_DOCSTRING_NOTE}
    """

    return glm.degrees(angle) if use_radians else angle


def angle_to_radians(angle):
    f"""Return angle according to ``use_radians`` in radians.

    :param angle: The angle depending on ``use_radians``
    :returns: The angle in radians

    {_ANGLE_DOCSTRING_NOTE}
    """

    return angle if use_radians else glm.radians(angle)


def angle_of(v: vec2) -> float:
    f"""Return the angle of ``v`` in the unit specified by ``use_radians``.

    :param v: The vector in question
    :return: Angle of ``v`` in either degrees or radians, depending on ``use_radians``

    {_ANGLE_DOCSTRING_NOTE}
    """

    return angle_from_radians(glm.atan2(v.y, v.x))


def clamp_vec2(v: vec2, l: float) -> vec2:
    """Return a copy of ``v`` clamped to length ``l``.

    :param v: The vector to clamp
    :param l: The length to clamp the vector to
    :returns: Clamped vector
    """

    return v if glm.length(v) <= l else glm.normalize(v) * l


def scale_vec2_by(v: vec2, f: float) -> vec2:
    """Return a copy of ``v`` scaled by factor ``f``.

    :param v: The vector to clamp
    :param f: The factor by which to scale the vector
    :returns: Scaled vector
    """

    return glm.normalize(v) * glm.length(v) * f


def scale_vec2_to(v: vec2, l: float):
    """Return a copy of ``v`` scaled to length ``l``.

    :param v: The vector to clamp
    :param l: The length to scale the vector to
    :returns: Clamped vector
    """

    return glm.normalize(v) * l


def sys_aim_at(eid: EntityID, prsa: PRSA, aim_at: EntityID) -> None:
    """Update prsa.rotation to point towards the target.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param aim_at: The target entity this entity is pointing towards

    """

    pprsa = ecs.comp_of_eid(aim_at, Comp.PRSA)
    delta = pprsa.pos - prsa.pos
    prsa.rotation = angle_of(delta)


def sys_align_force(eid: EntityID, prsa: PRSA, force: vec2, align_force: bool):
    """Align the entity with a force impacting it.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param force: The force to align with
    :param align_force: The marker component to align this entity with the
        given force. The existence of this component alone is sufficient, its
        value is ignored.

    """

    if not force: return

    prsa.rotation = angle_of(force)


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

    .. note::

        The offset angle from the Anchor component is rotated in sync with the
        parent's angle.

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param anchor: The Anchor component containing the parent entity ID and an
        offset vector
    """

    pprsa = ecs.comp_of_eid(anchor.parent, Comp.PRSA)
    rad = angle_to_radians(pprsa.rotation)
    real_offset = glm.rotate(anchor.offset, rad) * pprsa.scale
    prsa.pos = pprsa.pos + real_offset


def sys_attractor(eid: EntityID, prsa: PRSA, momentum: vec2, attractor: Attractor, *, dt: float) -> None:
    pprsa = ecs.comp_of_eid(attractor.attractor, Comp.PRSA)

    v = pprsa.pos - prsa.pos
    if glm.length(v) == 0:
        return

    momentum += glm.normalize(v) * attractor.force * dt


def sys_curve(eid: ecs.EntityID, momentum: vec2, turn: float, *, dt: float) -> None:
    """Apply a turn of degrees per second to the momentum.

    :param eid: The EntityID
    :param momentum: The momentum of the entity
    :param turn: The amount of turn applied to the momentum in `degrees/s`
    :param dt: Delta time

    """

    momentum.xy = glm.rotate(momentum, angle_to_radians(turn * dt)).xy


def sys_force(eid: ecs.EntityID, momentum: vec2, force: vec2, *, dt: float) -> None:
    """Apply a force to the momentum.

    :param eid: The EntityID
    :param momentum: The momentum of the entity
    :param force: The force modifying the momentum
    :param dt: Delta time

    """

    momentum.xy = momentum + force * dt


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


def sys_lerp_force(eid: EntityID, lerp: LerpThing, force: vec2) -> None:
    """Lerp the magnitude of a force impacting the entity.

    :param eid: The entity ID
    :param lerp: A `pgcooldown.LerpThing` for the momentum change.
    :param force: The force impacting the entity

    """

    force.xy = glm.normalize(force) * lerp()
    if lerp.finished():
        ecs.remove_component(eid, Comp.LERP_FORCE)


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
    prsa.pos = lerp.anchor + lerp.direction * progress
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


def sys_clamp_momentum(eid: ecs.EntityID, momentum: vec2, momentum_limit) -> None:
    """Limit the magnitude of a momentum that's under force.

    :param eid: The EntityID
    :param momentum: The momentum of the entity
    :param momentum_limit: The maximum allowed magnitude of the momentum

    """

    if momentum_limit == 0:
        momentum.xy = (0, 0)
        return

    l = glm.length(momentum)
    if l > momentum_limit:
        momentum.xy = glm.normalize(momentum) * momentum_limit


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
    """Make the entity track another entity by true proportional navigation (TPN).

    :param eid: The entity ID
    :param prsa: The PRSA transform object of the entity
    :param momentum: The momentum of the entity
    :param track: The configuration object for the targeting
    :param dt: Delta time

    Set track.pnp to use PPN instead of TPN (See ``TrackPropNav`` component).

    When using TPN, and the target has a momentum component, this is used to
    calculate the delta-velocity.  If it doesn't, `sys_track_propnav` will
    track the target's position itself, which results in not doing any
    adjustments at the first frame.
    """

    m_pos = prsa.pos
    t_pos = ecs.comp_of_eid(track.target, Comp.PRSA).pos

    # TPN uses the delta of momemtums, while PPN just uses the missile's
    # momentu as base.
    if track.ppn:
        d_momentum = -momentum
    else:
        # Use the target's momentum if available, otherwise call it by
        # comparing the current target position with the previous frame's
        try:
            t_momentum = ecs.comp_of_eid(track.target, Comp.MOMENTUM)
        except ecs.UnknownComponentError:
            if track._target_prev_pos is None:
                track._target_prev_pos = t_pos
                return

            t_momentum = track._target_prev_pos - t_pos
            G.renderer.draw_color = 'cyan'
            G.renderer.draw_line(t_pos, t_pos + t_momentum)

        d_momentum = t_momentum - momentum
        G.renderer.draw_color = 'red'
        G.renderer.draw_line(m_pos, t_pos)

    los = t_pos - m_pos
    los2 = glm.dot(los, los)

    if los2 < track.splash_radius * track.splash_radius:
        ecs.add_component(eid, Comp.IS_KILLED, True)
        return

    rad_turn_rate = angle_to_radians(track.max_turn_rate)
    # This is the actual (TP)PN magic part
    # Turn rate is cross product of los x delta_momentum / dot product of los
    #
    # Note: The angle units in the configuration object can be either degrees
    # or radians.  This double conversion assumes, `use_radians` is set
    # appropriately.  It will convert the radians result from the PN formular
    # to whatever angle flavour is configured, clamp it, then convert the
    # result back to radians for the rotation.
    los_turn_rate = (los.x * d_momentum.y - los.y * d_momentum.x) / los2
    rad_required_turn_rate = track.navigation_constant * los_turn_rate
    deg_required_turn_rate = angle_from_radians(rad_required_turn_rate)
    clamped_turn_rate = min(track.max_turn_rate, max(track.max_turn_rate, deg_required_turn_rate))

    momentum.xy = glm.rotate(momentum, angle_to_radians(clamped_turn_rate * dt))


__all__ = [
    'Anchor',
    'Attractor',
    'LerpPosition',
    'PRSA',
    'TrackDirect',
    'TrackPropNav',
    'angle_from_degrees',
    'angle_from_radians',
    "angle_of",
    "angle_to_degrees",
    'angle_to_radians',
    'clamp_vec2',
    'scale_vec2_by',
    'scale_vec2_to',
    'sys_aim_at',
    'sys_align_force',
    'sys_align_momentum',
    'sys_align_with',
    'sys_anchor',
    'sys_attractor',
    'sys_clamp_momentum',
    'sys_curve',
    'sys_force',
    'sys_friction',
    'sys_gravity',
    'sys_lerp_alpha',
    'sys_lerp_angle',
    'sys_lerp_force',
    'sys_lerp_momentum',
    'sys_lerp_position',
    'sys_lerp_scale',
    'sys_momentum',
    'sys_reset_prsa_offset',
    'sys_track_direct',
    'sys_track_propnav'
]

"""The projects' figures: one schematic of the central idea of each project, drawn for the front page.

FIGURES maps a repository name to (accessible description, caption, SVG content). Every figure has the same frame,
360 by 200, and the same roles: .ln the subject, .hot the point the project turns on, .dim what supports them.
Colours come from research.css, so the figures follow the light and dark themes. A label with data-tex is set by MathJax.
"""
from html import escape
from math import cos, pi, sin, sqrt


def text(x, y, label, cls='', anchor='middle'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{cls}">{escape(label)}</text>'


def tex(x, y, source, plain, cls='', anchor='middle'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="tex {cls}" data-tex="{escape(source, quote=True)}">{escape(plain)}</text>'


def line(x1, y1, x2, y2, cls='ln'):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{cls}"/>'


def arrow(x1, y1, x2, y2, cls='ln'):
    """A line with an open head at its second end."""
    d = sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
    ux, uy = (x2 - x1) / d, (y2 - y1) / d
    head = ' '.join(f'{x2 - 8 * ux + s * 4.5 * uy:.1f},{y2 - 8 * uy - s * 4.5 * ux:.1f}' if s else f'{x2},{y2}' for s in (1, 0, -1))
    return line(x1, y1, x2, y2, cls) + f'<polyline points="{head}" class="{cls.replace("dash", "")}"/>'


def box(x, y, w, h, *labels):
    top = y + h / 2 + 4.5 - 8 * (len(labels) - 1)
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" class="ln"/>'
            + ''.join(text(x + w / 2, top + 16 * i, label) for i, label in enumerate(labels)))


def dot(x, y, cls='pt', r=5):
    return f'<circle cx="{x}" cy="{y}" r="{r}" class="{cls}"/>'


def foundations():
    return (line(190, 45, 190, 160, 'dim dash') + line(190, 45, 310, 160, 'dim') + arrow(50, 160, 310, 160) + arrow(50, 160, 190, 45)
            + line(50, 160, 190, 160, 'hot') + tex(326, 164, 'u', 'u') + tex(190, 34, 'v', 'v')
            + tex(98, 92, r'\lVert v\rVert', '‖v‖') + tex(278, 96, r'\lVert u-v\rVert', '‖u − v‖')
            + tex(120, 186, r'\braket{u}{v}/\lVert u\rVert', '⟨u|v⟩/‖u‖', 'hot-label'))


def impossibilities():
    return (arrow(56, 72, 128, 72) + arrow(56, 132, 128, 132) + box(130, 46, 84, 112, 'copy') + arrow(216, 72, 296, 72, 'dim dash')
            + arrow(216, 132, 296, 132, 'dim dash') + tex(34, 77, r'\ket{\psi}', '|ψ⟩') + tex(34, 137, r'\ket{0}', '|0⟩')
            + tex(320, 77, r'\ket{\psi}', '|ψ⟩') + tex(320, 137, r'\ket{\psi}', '|ψ⟩')
            + line(234, 80, 278, 124, 'hot') + line(278, 80, 234, 124, 'hot'))


def consciousness():
    xs, names = [36, 108, 180, 252, 324], ['system', 'detector', 'eye', 'brain', 'observer']
    out = ''.join(line(a + 13, 112, b - 13, 112) for a, b in zip(xs, xs[1:]))
    out += ''.join(line(x, 66, x, 158, 'hot dash') for x in (72, 144, 216, 288))
    out += ''.join(dot(x, 112, 'pt' if i == 0 else 'ring', 12) + text(x, 184, n, 'small') for i, (x, n) in enumerate(zip(xs, names)))
    return out + arrow(180, 48, 72, 48, 'hot') + arrow(180, 48, 288, 48, 'hot') + text(180, 34, 'where is the cut?', 'hot-label')


def measurement():
    # Sharpness of two spin components at right angles, each from 0 to 1: one measurement gives both inside the unit circle.
    return ('<path d="M110,165 L110,35 A130,130 0 0 1 240,165 Z" class="body"/><path d="M110,35 A130,130 0 0 1 240,165" class="hot"/>'
            + line(110, 35, 240, 35, 'dim dash') + line(240, 35, 240, 165, 'dim dash') + arrow(110, 165, 268, 165) + arrow(110, 165, 110, 16)
            + dot(240, 35, 'hotpt') + text(250, 32, 'both exact:', 'small hot-label', 'start') + text(250, 47, 'impossible', 'small hot-label', 'start')
            + text(158, 118, 'measured') + text(158, 134, 'together') + text(190, 186, 'sharpness of one spin component', 'small')
            + text(100, 96, 'sharpness', 'small', 'end') + text(100, 111, 'of the other', 'small', 'end'))


def kets():
    # Amplitudes of two systems as a square array: local changes of basis make it diagonal, and the diagonal holds the Schmidt coefficients.
    def grid(x0, y0, mark):
        return ''.join(f'<rect x="{x0 + 26 * c}" y="{y0 + 26 * r}" width="26" height="26" class="{"body" if mark(r, c) else "dim"}"/>'
                       for r in range(4) for c in range(4))
    return (grid(30, 40, lambda r, c: True) + grid(226, 40, lambda r, c: False)
            + ''.join(dot(239 + 26 * k, 53 + 26 * k, 'hotpt', size) for k, size in enumerate((10, 7.5, 5, 3)))
            + arrow(146, 92, 214, 92) + text(180, 78, 'local bases', 'small')
            + text(82, 168, 'all amplitudes', 'small') + text(278, 168, 'Schmidt coefficients', 'small hot-label'))


def unitary():
    # The unitary group as a curved patch: a circuit is a path of allowed steps from the identity to U, the geodesic the shortest curve.
    return ('<path d="M24,150 Q100,20 336,34 Q352,110 300,176 Q160,128 24,150 Z" class="body"/>'
            + '<path d="M62,136 Q160,46 296,72" class="hot"/><polyline points="62,136 62,136 104,140 126,104 176,122 200,84 254,108 296,72" class="ln"/>'
            + ''.join(dot(x, y, r=3) for x, y in ((104, 140), (126, 104), (176, 122), (200, 84), (254, 108)))
            + dot(62, 136) + dot(296, 72, 'hotpt') + tex(58, 122, 'I', 'I') + tex(314, 72, 'U', 'U', 'hot-label')
            + text(232, 52, 'shortest path', 'small hot-label') + text(222, 140, 'gates, one after another', 'small'))


def entanglement():
    # States by how they answer the partial-transpose test, drawn as nested regions; the labels sit in the regions.
    return ('<ellipse cx="180" cy="100" rx="172" ry="94" class="ln"/><ellipse cx="180" cy="116" rx="124" ry="66" class="hot"/>'
            '<ellipse cx="180" cy="134" rx="78" ry="32" class="body"/>' + text(180, 34, 'all states', 'small')
            + text(180, 71, 'PPT', 'small') + text(180, 92, 'bound entangled', 'hot-label') + text(180, 139, 'separable'))


def quantumexperiments():
    def square(x, y, s, sides):
        p = [(x, y), (x + s, y), (x + s, y + s), (x, y + s)]
        edges = {'h': [(0, 1), (2, 3)], 'v': [(1, 2), (3, 0)]}
        return (''.join(line(*p[a], *p[b], 'ln' if side == 'h' else 'hot') for side in sides for a, b in edges[side])
                + ''.join(dot(*q, r=6 if s > 60 else 4) for q in p))
    return (square(28, 55, 90, 'hv') + text(154, 106, '=', 'big') + square(190, 32, 46, 'h') + square(190, 122, 46, 'v')
            + text(213, 106, '+', 'big') + tex(296, 60, r'\ket{0000}', '|0000⟩') + tex(296, 150, r'\ket{1111}', '|1111⟩', 'hot-label'))


def teleportation():
    return (box(12, 66, 110, 46, 'Bell', 'measurement') + box(238, 66, 100, 46, 'correction') + arrow(48, 164, 48, 114)
            + tex(48, 186, r'\ket{\psi}', '|ψ⟩') + arrow(172, 168, 98, 114, 'hot') + arrow(188, 168, 286, 114, 'hot') + dot(180, 172, 'hotpt')
            + text(180, 194, 'entangled pair', 'small hot-label') + line(122, 86, 234, 86, 'dim') + line(122, 92, 234, 92, 'dim')
            + '<polyline points="228,82 236,89 228,96" class="dim"/>' + text(180, 74, 'two bits', 'small')
            + arrow(288, 66, 288, 36) + tex(288, 24, r'\ket{\psi}', '|ψ⟩'))


def superconducting():
    normal = lambda x: 112 - 0.0011 * (x - 50) ** 2
    curve = lambda a, b: 'M' + ' L'.join(f'{x},{normal(x):.1f}' for x in range(a, b + 1, 5))
    return (arrow(50, 164, 338, 164, 'dim') + arrow(50, 164, 50, 22, 'dim') + f'<path d="{curve(50, 170)}" class="dim dash"/>'
            + f'<path d="{curve(170, 320)}" class="ln"/><path d="M170,{normal(170):.1f} C164,{normal(170) + 4:.1f} 168,162 160,162 L52,162" class="hot"/>'
            + tex(168, 184, 'T_c', 'Tc', 'hot-label') + text(338, 184, 'temperature', 'small', 'end') + text(60, 30, 'resistance', 'small', 'start'))


def types():
    return (text(92, 40, 'proof', 'small') + text(264, 40, 'program', 'small')
            + tex(92, 92, r'A\to B\qquad A', 'A → B    A') + line(34, 106, 150, 106) + tex(92, 134, 'B', 'B', 'hot-label')
            + tex(264, 92, r'f:A\to B\quad a:A', 'f : A → B   a : A') + line(196, 106, 332, 106) + tex(264, 134, r'f\,a:B', 'f a : B', 'hot-label')
            + tex(172, 111, r'\cong', '≅', 'big'))


def agents():
    return (box(16, 74, 96, 52, 'agent') + box(248, 74, 96, 52, 'environment')
            + '<path d="M64,74 C64,20 296,20 296,68" class="hot"/><polyline points="291,60 296,69 301,60" class="hot"/>'
            + '<path d="M296,126 C296,180 64,180 64,132" class="ln"/><polyline points="59,140 64,131 69,140" class="ln"/>'
            + text(180, 56, 'action', 'hot-label') + text(180, 153, 'observation'))


def asteroid():
    # A 2:1 body seen from its equator; its brightness follows the projected area, sqrt(sin² + cos²/4) of the full one.
    area = lambda t: sqrt(sin(2 * pi * t) ** 2 + cos(2 * pi * t) ** 2 / 4)
    x = lambda t: 50 + 270 * t
    points = ' L'.join(f'{x(i / 80):.1f},{170 - 72 * area(i / 80):.1f}' for i in range(81))
    return (''.join(f'<ellipse cx="{x(t):.1f}" cy="44" rx="{24 * area(t):.1f}" ry="12" class="body"/>' for t in (0, .25, .5, .75, 1))
            + arrow(30, 170, 344, 170, 'dim') + arrow(30, 170, 30, 82, 'dim') + f'<path d="M{points}" class="hot"/>'
            + text(38, 86, 'brightness', 'small', 'start') + text(344, 190, 'one rotation', 'small', 'end'))


FIGURES = {
    'foundations': ('Two vectors u and v, the length of v, the distance between them, and the projection of v on u given by their inner product.',
                    'One inner product fixes length, angle and distance at once. Quantum probability rests on this geometry.', foundations),
    'impossibilities': ('A device takes an unknown state and a blank state; its two output copies are crossed out.',
                        'No-cloning: no process turns one unknown state \\(\\ket{\\psi}\\) into two.', impossibilities),
    'consciousness': ('A chain from system to detector, eye, brain and observer, with a possible cut between each pair.',
                      'Von Neumann’s chain. The cut between what is measured and what observes can be placed at any link.', consciousness),
    'measurement': ('A square of the sharpness of two spin components. A quarter disc inside it holds the pairs that one measurement can give; the corner where both are exact lies outside.',
                    'Two spin components at right angles can be measured together if both are blurred enough: inside the curve one measurement gives both.', measurement),
    'kets': ('Two square arrays. The first holds all amplitudes of a state of two systems. After a change of local bases only the diagonal of the second is filled, with decreasing entries.',
             'For two systems, a change of basis on each side leaves only the Schmidt coefficients. For three or more, no such diagonal form exists in general.', kets),
    'unitary': ('A curved surface standing for all unitary operations. A smooth curve and a path of short straight steps both lead from the identity to a point U.',
                'Each unitary operation is a point, and a circuit is a path of allowed steps from the identity to it. How far the shortest path determines the number of gates is one of the questions.', unitary),
    'entanglement': ('Nested regions of quantum states: separable states inside the states with a positive partial transpose, inside all states.',
                     'States with a positive partial transpose (PPT) are separable or bound entangled: no pure entanglement can be distilled from them. Whether bound entanglement also exists outside PPT is open.', entanglement),
    'quantumexperiments': ('A square graph of four photon paths and four pair sources equals the sum of its two perfect matchings, the terms 0000 and 1111.',
                           'Vertices are photon paths and edges are pair sources. Each perfect matching gives one term of the four-photon state.', quantumexperiments),
    'teleportation': ('A state enters a Bell measurement with half of an entangled pair; two bits go to the receiver, whose correction recovers the state.',
                      'A shared pair and two classical bits carry \\(\\ket{\\psi}\\) to the receiver. The original does not survive.', teleportation),
    'superconducting': ('Resistance against temperature: it falls to zero below the critical temperature, where a normal metal would keep some resistance.',
                        'Resistance vanishes below the critical temperature \\(T_c\\). A normal metal (dashed) keeps some.', superconducting),
    'types': ('Two rules side by side: from A implies B and A infer B; from a function f and an argument a form f a of type B.',
              'One rule read twice: a step in a proof, and a function applied to its argument.', types),
    'agents': ('A loop: the agent acts on its environment, and the environment returns an observation.',
               'An agent acts, observes the result, and chooses its next action.', agents),
    'asteroid': ('An elongated body seen at five moments of one rotation, above its brightness curve, which has two peaks.',
                 'An elongated body brightens twice in each rotation, so its light curve carries its shape and spin.', asteroid),
}


def draw_figure(entry, view='0 0 360 200', cls=''):
    """An entry (accessible description, caption, drawing) as a figure."""
    label, caption, draw = entry
    return (f'<figure class="project-figure{" " + cls if cls else ""}"><svg viewBox="{view}" role="img" aria-label="{escape(label, quote=True)}">{draw()}</svg>'
            f'<figcaption>{caption}</figcaption></figure>')


def figure(repo):
    return draw_figure(FIGURES[repo])

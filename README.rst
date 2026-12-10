tinyecs-compsys-dynamics
========================

.. warning::
   This is released under the _"release early, release often"_ model, there is
   a reason the version numbers are so low.  Things are somewhat solid, but
   expect breakage.

``tinyecs.compsys.dynamics`` provides systems and components dealing with
graphic backend independent entity dynamics.

Synopsis
--------

This package relies on registered component IDs from ``tinyecs-compsys-base``.
It should not be used standalone, but instead be automatically detected and
registered with the top level ``tinyecs.compsys`` package.

.. code:: python

   import tinyecs.compsys as cs

   cs.register()

Installation
------------

It's up to you, if you install the currently provided `compsys` packages from
`tinyecs` by using

.. code:: console

   pip install tinyecs[base,dynamics]

or include them by adding specific dependencies:

.. code:: console

   pip install tinyecs
   pip install tinyecs-compsys
   pip install tinyecs-compsys-base
   pip install tinyecs-compsys-dynamics

Support / Contributing
----------------------

Issues can be opened on `github issues`_

.. _github issues: https://github.com/dickerdackel/tinyecs-compsys-dynamics/issues


License
-------

This software is provided under the MIT license.

See LICENSE file for details.

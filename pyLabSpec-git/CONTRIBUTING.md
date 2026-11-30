Access
======

One should first request developer access. It is not necessary to be an [MPG](https://www.mpg.de/de)/[MPCDF](http://www.mpcdf.mpg.de/) member.

It is then suggested to upload the public version of your SSH key using the `User Settings` dialog available at `https://gitlab.mpcdf.mpg.de/profile/keys` and use the SSH-based method of git cloning/pushing/pulling.



Content
=======

While the layout of the modules may appear complicated, this was only done to reduce clutter. New modules may be added to the current folder hierarchy, or new directories/categories may also even be added. Just try to stick to previous conventions. Or just ask someone. PyLabSpec is very ad-hoc and we are fine with this.

If you are severely modifying something, we first ask that you create a new branch so as to avoid conflicts in the `master` branch. A workflow based on that of [here](http://nvie.com/posts/a-successful-git-branching-model/) and [here](https://www.atlassian.com/git/tutorials/comparing-workflows#feature-branch-workflow) has been used in the past to much success. You should try it..

External dependencies should be minimized.

Sometimes code from some other projects have been added, or their classes have been subclassed to fix bugs or extend their functionality. One must be careful about copyrights, and therefore only import BSD-/MIT-licensed code. When doing so, internal documentation should be used to provide sufficient reference to copyrights/licenses/sources.



Style
=====

It was once agreed upon that we should stick to the [Python Style Guide (i.e. PEP8)](https://www.python.org/dev/peps/pep-0008/). A number of tools are available to help with this.

The only controversy that has arisen thus far is indentation (tabs vs spaces). We have agreed to disagree, and therefore some files use spaces and some files use tabs. The only strict rule is to stick with the convention that was set. You can begin a new file as you like, but you must use whatever has been previously defined.



Documentation
=============

All code must be thoroughly internally-documented.

Docstrings must be found at the top of all modules and class/method definitions. These docstrings are then used for the generation of documentation using `sphinx`. At the minimum, these docstrings should include a brief description of the class/method, and a listing of the inputs/outputs. More extensive documentation can be saved for the `/doc` directory.

It is also strongly recommended to use annotations by way of comments, for explaining why this/that code exists, especially if it may not seem intuitive at first glance, and absolutely if something was required to fix/prevent a bug.



Misc.
=====

For more information, *buy somebody a beer!*

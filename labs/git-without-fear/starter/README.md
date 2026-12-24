# Trails: Git without fear

Trails is a small website about treks in the Sahyadri hills, written by three friends. Every chapter of the course has
its own folder here. It is made fresh when you open the chapter. Inside it you find:

- `trails`: the website's repository. The tasks of the chapter happen here, and Check looks at it.
- `practice`: a small repository for the examples of the chapter. Try things out in it as much as you like.
  (Chapters 3 and 14 work in `trails` only.)
- `server`: in some chapters, the repositories that play the server. In real life that would be GitHub or GitLab.
- Some chapters have one or two more folders, such as `meera` or `conflict`. The lesson says what they are for.

To begin a chapter again, run its setup, and go into the folder again. For chapter 5:

    bash /lab/setup/05.sh
    cd /workspace/05-merge-conflicts/trails

This removes what you did in the repositories of that chapter. The other chapters, and your progress, stay.

A chapter has no `practice` folder? Press **Reset lab** once:
you get a new machine. Your progress stays, but the files you made in the lab do not.

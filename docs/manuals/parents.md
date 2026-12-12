# Manual: parents

There are two ways your child can use ARC<sub>x</sub> at home:

- **On your own computer.** Install ARC<sub>x</sub> and use it like a school does.
- **On your phone, with the school's progress.** Your child takes practice home from school.

## On your own computer

1. **Install it:** download the installer and follow [Install](../INSTALL.md). Windows uses the `.exe` file; Ubuntu, Debian or Linux Mint use the `.deb`.
2. **Open ARC<sub>x</sub>.** A black window opens, then the tutor. Keep the black window open while your child practises.
3. **Choose your PIN:** tap **For teachers and parents** at the bottom. The first time, choose a PIN (4 to 8 numbers). You don't need a teachers' PIN. Keep the PIN from your child.
4. **Make your child's card:** in **Learners and their pictures**, type a nickname and choose an animal, then press **Make the card**. Show your child their **3 secret pictures**.
5. **Show your child how to sign in:** tap their card, then the 3 pictures in order. The [learners' manual](learners.md) shows the rest.

**What you can see:** everything a teacher sees, for your children: **Class progress**, the **mark book**, and **Check a learner's level**. Under **This computer** you can also check the AI helper, the read-aloud voice and updates.

**Forgot your PIN?** Close ARC<sub>x</sub> and open a terminal (Linux) or PowerShell (Windows).
- **Linux:** run `arcx --reset-pins`.
- **Windows:** run `& "$env:LOCALAPPDATA\Programs\ARCx\arcx.exe" --reset-pins`.

Then open ARC<sub>x</sub> and choose a new PIN. Your child's progress is kept.

## Practising at home

This works if your child's school uses a hub (a laptop or a Raspberry Pi that the class's tablets connect to).

1. **At school**, on your phone: your child signs in on ARC<sub>x</sub> and taps **Take practice home**. The phone saves 15 problems, with their hints.
2. **At home**, with no internet: open ARC<sub>x</sub> on the phone and tap **Practise at home**. This button only shows when the phone is away from the school hub.
3. **Back at school:** the answers go to the teacher by themselves the next time the phone is on the school Wi-Fi with ARC<sub>x</sub> open. They count on the day your child gave them.

Each phone holds one batch. Taking a new one replaces the old one.

**Keep the ARC<sub>x</sub> tab open** between school and home, unless the hub's address starts with `https://`. Browsers only keep the app on a phone for secure addresses. Answers already given are kept either way.

## Privacy

On your own computer, your child's progress stays on that computer and is never sent anywhere. Uninstalling ARC<sub>x</sub> keeps it. [Install](../INSTALL.md#where-learner-progress-is-kept) says where it is and how to delete it. See also [Child safety](../CHILD_SAFETY.md).

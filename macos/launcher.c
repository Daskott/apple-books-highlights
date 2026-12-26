// Runs the sync script, and nothing else.
// macOS grants Full Disk Access per program. Giving it to this launcher
// avoids giving it to Python, which would cover every background Python script.
#include <spawn.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>

extern char **environ;

int main(void) {
    char *command[] = {"/usr/bin/python3", SCRIPT, NULL};
    pid_t child;
    int status;
    int error = posix_spawn(&child, command[0], NULL, NULL, command, environ);
    if (error) {
        fprintf(stderr, "Could not start Python: %s\n", strerror(error));
        return 1;
    }
    if (waitpid(child, &status, 0) < 0) return 1;
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}

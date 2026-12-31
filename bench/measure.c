// Linux-only process supervisor. Keep Python's memory out of child peak RSS.
#define _GNU_SOURCE
#include <errno.h>
#include <limits.h>
#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static void die(const char *what) {
    perror(what);
    exit(125);
}

static long number(const char *arg, long minimum, long maximum) {
    char *end;
    errno = 0;
    long parsed = strtol(arg, &end, 10);
    if (errno || end == arg || *end || parsed < minimum || parsed > maximum) {
        fprintf(stderr, "invalid limit or processor: %s\n", arg);
        exit(125);
    }
    return parsed;
}

static int64_t now_ns(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) die("clock_gettime");
    return (int64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

static double seconds(struct timeval value) {
    return value.tv_sec + value.tv_usec / 1000000.0;
}

int main(int argc, char **argv) {
    if (argc < 7) {
        fprintf(stderr, "usage: measure MILLISECONDS MIB CPU OUT ERR COMMAND [ARGS...]\n");
        return 125;
    }
    const int64_t limit = number(argv[1], 1, INT_MAX) * 1000000LL;
    const rlim_t bytes = (rlim_t)number(argv[2], 1, INT_MAX) * 1024 * 1024;
    const int cpu = (int)number(argv[3], -1, CPU_SETSIZE - 1);
    if (cpu >= 0) {
        cpu_set_t set;
        CPU_ZERO(&set);
        CPU_SET(cpu, &set);
        if (sched_setaffinity(0, sizeof(set), &set)) die("sched_setaffinity");
    }
    sigset_t blocked, original;
    sigemptyset(&blocked);
    sigaddset(&blocked, SIGCHLD);
    if (sigprocmask(SIG_BLOCK, &blocked, &original)) die("sigprocmask");

    const pid_t parent = getpid();
    const int64_t start = now_ns();
    const pid_t pid = fork();
    if (pid < 0) die("fork");
    if (!pid) {
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent) _exit(125);
        if (setpgid(0, 0)) die("setpgid");
        if (sigprocmask(SIG_SETMASK, &original, NULL)) die("sigprocmask");
        if (!freopen(argv[4], "w", stdout) || !freopen(argv[5], "w", stderr)) die("freopen");
        const struct rlimit memory = {bytes, bytes}, no_core = {0, 0};
        if (setrlimit(RLIMIT_AS, &memory) || setrlimit(RLIMIT_CORE, &no_core)) die("setrlimit");
        execvp(argv[6], argv + 6);
        die("execvp");
    }
    int status = 0, timeout = 0;
    struct rusage usage;
    for (;;) {
        const pid_t reaped = wait4(pid, &status, WNOHANG, &usage);
        if (reaped == pid) break;
        if (reaped < 0 && errno != EINTR) die("wait4");
        const int64_t left = start + limit - now_ns();
        if (left <= 0) {
            timeout = 1;
            if (kill(-pid, SIGKILL) && errno == ESRCH) kill(pid, SIGKILL);
            while (wait4(pid, &status, 0, &usage) < 0)
                if (errno != EINTR) die("wait4");
            break;
        }
        const struct timespec interval = {left / 1000000000, left % 1000000000};
        if (sigtimedwait(&blocked, NULL, &interval) < 0 && errno != EINTR && errno != EAGAIN)
            die("sigtimedwait");
    }
    const int64_t elapsed = now_ns() - start;
    const int code = WIFEXITED(status) ? WEXITSTATUS(status) : -WTERMSIG(status);
    printf("{\"exit\":%d,\"timeout\":%d,\"wall_s\":%.9f,\"user_s\":%.6f,"
           "\"system_s\":%.6f,\"rss_kib\":%ld}\n",
           code, timeout || elapsed > limit, elapsed / 1e9, seconds(usage.ru_utime),
           seconds(usage.ru_stime), usage.ru_maxrss);
    return 0;
}

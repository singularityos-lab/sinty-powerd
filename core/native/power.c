#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <linux/genetlink.h>
#include <linux/input.h>
#include <linux/netlink.h>
#include <stdint.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>

#include "foundation/library.h"

#define POWER_PATH 4096
#define THERMAL_EVENT_TRIP_UP 5
#define THERMAL_EVENT_TRIP_DOWN 6
#define THERMAL_ATTR_ZONE_ID 2

static int power_path(const fdn_string *path, char *out, size_t size) {
    if (path->length >= size || memchr(path->data, 0, path->length) != NULL) {
        return -1;
    }
    memcpy(out, path->data, path->length);
    out[path->length] = '\0';
    return 0;
}

/* Reports whether the caller may write a file. */
int32_t power_writable(const fdn_string *path) {
    char name[POWER_PATH];
    if (power_path(path, name, sizeof name) != 0) {
        return 0;
    }
    return access(name, W_OK) == 0;
}

static const struct nlattr *find_attr(const void *data, int length, int kind) {
    const struct nlattr *attr = data;
    while (length >= (int)NLA_HDRLEN && attr->nla_len >= NLA_HDRLEN &&
           attr->nla_len <= length) {
        if ((attr->nla_type & NLA_TYPE_MASK) == kind) {
            return attr;
        }
        int step = NLA_ALIGN(attr->nla_len);
        if (step > length) {
            break;
        }
        length -= step;
        attr = (const struct nlattr *)((const char *)attr + step);
    }
    return NULL;
}

static int thermal_group(int fd) {
    struct {
        struct nlmsghdr header;
        struct genlmsghdr generic;
        char attrs[32];
    } request;
    memset(&request, 0, sizeof request);
    struct nlattr *name = (struct nlattr *)request.attrs;
    name->nla_type = CTRL_ATTR_FAMILY_NAME;
    name->nla_len = NLA_HDRLEN + sizeof "thermal";
    memcpy(request.attrs + NLA_HDRLEN, "thermal", sizeof "thermal");
    request.header.nlmsg_len = NLMSG_LENGTH(GENL_HDRLEN) + NLA_ALIGN(name->nla_len);
    request.header.nlmsg_type = GENL_ID_CTRL;
    request.header.nlmsg_flags = NLM_F_REQUEST;
    request.header.nlmsg_seq = 1;
    request.generic.cmd = CTRL_CMD_GETFAMILY;
    request.generic.version = 2;
    struct sockaddr_nl kernel = {.nl_family = AF_NETLINK};
    if (sendto(fd, &request, request.header.nlmsg_len, 0, (struct sockaddr *)&kernel,
               sizeof kernel) < 0) {
        return -1;
    }
    union {
        struct nlmsghdr header;
        char bytes[8192];
    } reply;
    ssize_t count = recv(fd, reply.bytes, sizeof reply.bytes, 0);
    if (count < (ssize_t)NLMSG_LENGTH(GENL_HDRLEN) || reply.header.nlmsg_type == NLMSG_ERROR) {
        return -1;
    }
    int size = (int)reply.header.nlmsg_len;
    if (size > count) {
        size = (int)count;
    }
    const char *attrs = reply.bytes + NLMSG_LENGTH(GENL_HDRLEN);
    const struct nlattr *groups =
        find_attr(attrs, size - (int)NLMSG_LENGTH(GENL_HDRLEN), CTRL_ATTR_MCAST_GROUPS);
    if (groups == NULL) {
        return -1;
    }
    const struct nlattr *group = (const struct nlattr *)((const char *)groups + NLA_HDRLEN);
    int left = groups->nla_len - NLA_HDRLEN;
    while (left >= (int)NLA_HDRLEN && group->nla_len >= NLA_HDRLEN && group->nla_len <= left) {
        const char *inside = (const char *)group + NLA_HDRLEN;
        int length = group->nla_len - NLA_HDRLEN;
        const struct nlattr *label = find_attr(inside, length, CTRL_ATTR_MCAST_GRP_NAME);
        const struct nlattr *id = find_attr(inside, length, CTRL_ATTR_MCAST_GRP_ID);
        if (label != NULL && id != NULL && id->nla_len >= NLA_HDRLEN + 4 &&
            strncmp((const char *)label + NLA_HDRLEN, "event",
                    (size_t)(label->nla_len - NLA_HDRLEN)) == 0) {
            uint32_t value;
            memcpy(&value, (const char *)id + NLA_HDRLEN, 4);
            return (int)value;
        }
        int step = NLA_ALIGN(group->nla_len);
        if (step > left) {
            break;
        }
        left -= step;
        group = (const struct nlattr *)((const char *)group + step);
    }
    return -1;
}

/* Opens a socket that receives the thermal events of the kernel, or -1. */
int32_t power_thermal_subscribe(void) {
    int fd = socket(AF_NETLINK, SOCK_RAW | SOCK_CLOEXEC, NETLINK_GENERIC);
    if (fd < 0) {
        return -1;
    }
    struct sockaddr_nl local = {.nl_family = AF_NETLINK};
    int group = -1;
    if (bind(fd, (struct sockaddr *)&local, sizeof local) == 0) {
        group = thermal_group(fd);
    }
    if (group < 0 ||
        setsockopt(fd, SOL_NETLINK, NETLINK_ADD_MEMBERSHIP, &group, sizeof group) != 0 ||
        fcntl(fd, F_SETFL, fcntl(fd, F_GETFL) | O_NONBLOCK) != 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static int trip_crossed(const char *message, int length, uint32_t zone) {
    while (length >= (int)NLMSG_HDRLEN) {
        struct nlmsghdr header;
        memcpy(&header, message, sizeof header);
        int size = (int)header.nlmsg_len;
        if (size < (int)NLMSG_HDRLEN || size > length) {
            return 0;
        }
        const char *body = message + NLMSG_HDRLEN;
        int left = size - (int)NLMSG_HDRLEN;
        if (left >= (int)GENL_HDRLEN &&
            (body[0] == THERMAL_EVENT_TRIP_UP || body[0] == THERMAL_EVENT_TRIP_DOWN)) {
            const struct nlattr *id =
                find_attr(body + GENL_HDRLEN, left - (int)GENL_HDRLEN, THERMAL_ATTR_ZONE_ID);
            if (id != NULL && id->nla_len >= NLA_HDRLEN + 4) {
                uint32_t value;
                memcpy(&value, (const char *)id + NLA_HDRLEN, 4);
                if (value == zone) {
                    return 1;
                }
            }
        }
        int step = NLMSG_ALIGN(size);
        if (step > length) {
            break;
        }
        length -= step;
        message += step;
    }
    return 0;
}

/* Takes what the socket holds and reports whether a trip point of the zone
   was crossed, or events were lost. A negative result means the socket is
   of no use any more. */
int32_t power_thermal_crossed(int32_t fd, uint32_t zone) {
    char buffer[16384];
    int crossed = 0;
    for (;;) {
        ssize_t count = recv(fd, buffer, sizeof buffer, 0);
        if (count < 0) {
            if (errno == EINTR) {
                continue;
            }
            if (errno == EAGAIN) {
                return crossed;
            }
            if (errno == ENOBUFS) {
                crossed = 1;
                continue;
            }
            return -1;
        }
        if (trip_crossed(buffer, (int)count, zone)) {
            crossed = 1;
        }
    }
}

/* Opens an input device and tells which switches it has and how they
   stand, a bit for each code. Returns the descriptor, or -1 when the
   device cannot be read or has no switches. */
int32_t power_switches(const fdn_string *path, uint64_t *present, uint64_t *state) {
    char name[POWER_PATH];
    *present = 0;
    *state = 0;
    if (power_path(path, name, sizeof name) != 0) {
        return -1;
    }
    int fd = open(name, O_RDONLY | O_CLOEXEC | O_NONBLOCK);
    if (fd < 0) {
        return -1;
    }
    unsigned char bits[8] = {0};
    if (ioctl(fd, EVIOCGBIT(EV_SW, sizeof bits), bits) < 0) {
        close(fd);
        return -1;
    }
    unsigned char standing[8] = {0};
    (void)ioctl(fd, EVIOCGSW(sizeof standing), standing);
    for (int index = 0; index < 8; index++) {
        *present |= (uint64_t)bits[index] << (8 * index);
        *state |= (uint64_t)standing[index] << (8 * index);
    }
    if (*present == 0) {
        close(fd);
        return -1;
    }
    return fd;
}

/* Reads the next switch event of an input device. Returns 1 with the code
   and whether the switch is on, 0 when nothing waits, -1 when the device
   went away. */
int32_t power_switch_event(int32_t fd, uint32_t *code, int32_t *on) {
    struct input_event event;
    for (;;) {
        ssize_t count = read(fd, &event, sizeof event);
        if (count < 0) {
            if (errno == EINTR) {
                continue;
            }
            return errno == EAGAIN ? 0 : -1;
        }
        if (count != (ssize_t)sizeof event) {
            return -1;
        }
        if (event.type == EV_SW) {
            *code = event.code;
            *on = event.value != 0;
            return 1;
        }
    }
}

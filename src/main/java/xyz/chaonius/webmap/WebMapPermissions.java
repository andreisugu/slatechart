package xyz.chaonius.webmap;

import net.fabricmc.fabric.api.permission.v1.PermissionContext;
import net.fabricmc.fabric.api.permission.v1.PermissionPredicates;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.resources.Identifier;
import net.minecraft.server.permissions.PermissionCheck;
import net.minecraft.server.permissions.PermissionLevel;
import net.minecraft.server.permissions.PermissionProviderCheck;
import net.minecraft.server.permissions.PermissionSet;
import net.minecraft.server.permissions.Permissions;

import java.lang.reflect.Method;
import java.util.function.Predicate;

public final class WebMapPermissions {
    public static final String PERM_BASE = "slatechart.command";
    public static final String PERM_STATUS = "slatechart.command.status";
    public static final String PERM_HIDE = "slatechart.command.hide";
    public static final String PERM_HIDE_OTHERS = "slatechart.command.hide.others";
    public static final String PERM_SHOW = "slatechart.command.show";
    public static final String PERM_SHOW_OTHERS = "slatechart.command.show.others";
    public static final String PERM_RENDER = "slatechart.command.render";
    public static final String PERM_RELOAD = "slatechart.command.reload";
    public static final String PERM_CLEAR = "slatechart.command.clear";
    public static final String PERM_ADMIN = "slatechart.admin";

    private static final Method LUCK_CHECK_STACK;
    private static final boolean V1_PRESENT;

    static {
        Method mStack = null;
        try {
            Class<?> clazz = Class.forName("me.lucko.fabric.api.permissions.v0.Permissions");
            mStack = clazz.getMethod("check", CommandSourceStack.class, String.class, int.class);
        } catch (Throwable ignored) {
        }
        LUCK_CHECK_STACK = mStack;

        boolean v1 = false;
        try {
            Class.forName("net.fabricmc.fabric.api.permission.v1.PermissionPredicates");
            v1 = true;
        } catch (Throwable ignored) {
        }
        V1_PRESENT = v1;
    }

    private WebMapPermissions() {
    }

    @SuppressWarnings("unchecked")
    public static Predicate<CommandSourceStack> require(String permission, PermissionLevel defaultLevel) {
        if (V1_PRESENT) {
            try {
                Method custom = PermissionPredicates.class.getMethod("custom", Predicate.class, boolean.class);
                Predicate<PermissionContext> contextCheck = context -> {
                    if (context == null) {
                        return false;
                    }
                    CommandSourceStack source = context.get(PermissionContext.COMMAND_SOURCE_STACK);
                    return source != null && check(source, permission, defaultLevel);
                };
                Object predicate = custom.invoke(null, contextCheck, defaultLevel == PermissionLevel.ALL);
                return (Predicate<CommandSourceStack>) predicate;
            } catch (Throwable ignored) {
                // Older Fabric APIs do not have custom(); use their standard predicate next.
            }
            try {
                Identifier id = permissionIdentifier(permission);
                return (Predicate<CommandSourceStack>) (Object) PermissionPredicates.require(id, defaultLevel);
            } catch (Throwable ignored) {
                // Fall through to the vanilla provider check.
            }
        }
        PermissionCheck check = switch (defaultLevel) {
            case ALL -> PermissionCheck.AlwaysPass.INSTANCE;
            case MODERATORS -> new PermissionCheck.Require(Permissions.COMMANDS_MODERATOR);
            case GAMEMASTERS -> new PermissionCheck.Require(Permissions.COMMANDS_GAMEMASTER);
            case ADMINS -> new PermissionCheck.Require(Permissions.COMMANDS_ADMIN);
            case OWNERS -> new PermissionCheck.Require(Permissions.COMMANDS_OWNER);
        };
        return new PermissionProviderCheck<>(check);
    }

    public static boolean check(CommandSourceStack source, String permission, PermissionLevel defaultLevel) {
        if (source == null) {
            return false;
        }

        // Console / RCON always has full access
        if (source.getServer() != null && source.getEntity() == null) {
            return true;
        }

        // Master admin permission overrides all other checks
        if (!PERM_ADMIN.equals(permission)
                && checkInternal(source, PERM_ADMIN, PermissionLevel.GAMEMASTERS)) {
            return true;
        }

        return checkInternal(source, permission, defaultLevel);
    }

    @SuppressWarnings("unchecked")
    private static boolean checkInternal(CommandSourceStack source, String permission, PermissionLevel defaultLevel) {
        // 1. Check fabric-permissions-api-v0 (LuckPerms, FTB Ranks)
        if (LUCK_CHECK_STACK != null) {
            try {
                Object result = LUCK_CHECK_STACK.invoke(null, source, permission, defaultLevel.id());
                if (result instanceof Boolean b) {
                    return b;
                }
            } catch (Throwable ignored) {
            }
        }

        // 2. Check fabric-permission-api-v1 (Fabric API)
        if (V1_PRESENT) {
            try {
                Identifier id = permissionIdentifier(permission);
                Predicate<CommandSourceStack> pred = (Predicate<CommandSourceStack>) (Object) PermissionPredicates.require(id, defaultLevel);
                return pred.test(source);
            } catch (Throwable ignored) {
            }
        }

        // 3. Fallback to vanilla permission check
        return checkVanilla(source, defaultLevel);
    }

    private static Identifier permissionIdentifier(String permission) {
        String path = permission.substring("slatechart.".length()).replace('.', '_');
        return Identifier.fromNamespaceAndPath("slatechart", path);
    }

    public static boolean checkVanilla(CommandSourceStack source, PermissionLevel defaultLevel) {
        if (defaultLevel == PermissionLevel.ALL) {
            return true;
        }
        if (source.permissions() == null) {
            return false;
        }
        return checkVanillaPermissions(source.permissions(), defaultLevel);
    }

    private static boolean checkVanillaPermissions(PermissionSet permissions, PermissionLevel defaultLevel) {
        if (defaultLevel == PermissionLevel.ALL) {
            return true;
        }
        return switch (defaultLevel) {
            case ALL -> true;
            case MODERATORS -> permissions.hasPermission(Permissions.COMMANDS_MODERATOR);
            case GAMEMASTERS -> permissions.hasPermission(Permissions.COMMANDS_GAMEMASTER);
            case ADMINS -> permissions.hasPermission(Permissions.COMMANDS_ADMIN);
            case OWNERS -> permissions.hasPermission(Permissions.COMMANDS_OWNER);
        };
    }
}

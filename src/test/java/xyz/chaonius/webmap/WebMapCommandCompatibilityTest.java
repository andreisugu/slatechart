package xyz.chaonius.webmap;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.ArgumentType;
import net.minecraft.SharedConstants;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.server.Bootstrap;

import java.lang.reflect.Method;

/** Verifies that /webmap command registration links on both supported Minecraft lines. */
public final class WebMapCommandCompatibilityTest {
    private WebMapCommandCompatibilityTest() {
    }

    public static void main(String[] args) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        CommandDispatcher<CommandSourceStack> dispatcher = new CommandDispatcher<>();
        WebMapCommand.register(dispatcher);
        if (dispatcher.getRoot().getChild("webmap") == null) {
            throw new AssertionError("The /webmap command was not registered");
        }
        Method entityArgument = WebMapCommand.class.getDeclaredMethod("entityArgument", String.class);
        entityArgument.setAccessible(true);
        for (String methodName : new String[]{"player", "entities", "players"}) {
            Object argument = entityArgument.invoke(null, methodName);
            if (!(argument instanceof ArgumentType)) {
                throw new AssertionError(methodName + " did not return an ArgumentType");
            }
        }
        System.out.println("PASS: /webmap command registration and entity argument linkage");
    }
}

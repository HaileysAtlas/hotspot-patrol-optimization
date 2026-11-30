# Network spatial autocorrelation for the street segments of Beat 1122 with spdep.
# Neighbors: shared intersection; within 500 ft and 1,000 ft along the street network (NetworkX shortest paths between segment midpoints).
# Global: Moran's I (normal and 999 permutations), Geary's C, General G (row-standardized, as in the Local analysis).
# Local: Getis-Ord Gi* (binary weights incl. self, as ArcGIS HotSpots with no standardization), conditional-permutation Gi*, Local Moran's I.
suppressMessages(library(spdep))
set.seed(20261112)
S <- read.csv("segments_1122.csv")
n <- nrow(S)
mk_nb <- function(f) {
  e <- read.csv(f); nb <- vector("list", n)
  for (i in 1:n) { v <- sort(e$to[e$from == i]); nb[[i]] <- if (length(v)) as.integer(v) else 0L }
  class(nb) <- "nb"; attr(nb, "region.id") <- as.character(1:n); attr(nb, "sym") <- TRUE; nb
}
W <- list("Shared intersection" = mk_nb("w_contig.csv"), "Network 500 ft" = mk_nb("w_net500.csv"), "Network 1,000 ft" = mk_nb("w_net1000.csv"))
vars <- c(Training = "main", `2019-2023` = "all5", `First watch` = "first", `Second watch` = "second", `Third watch` = "third")
glob <- list(); loc <- S[, c("seg_id", "name")]
for (wn in names(W)) {
  nb <- W[[wn]]; lw <- nb2listw(nb, style = "W", zero.policy = TRUE)
  nbs <- include.self(nb); lwb <- nb2listw(nbs, style = "B", zero.policy = TRUE)
  for (vn in names(vars)) {
    x <- S[[vars[[vn]]]]
    mi <- moran.test(x, lw, zero.policy = TRUE, randomisation = TRUE)
    mc <- moran.mc(x, lw, nsim = 999, zero.policy = TRUE)
    gc <- geary.test(x, lw, zero.policy = TRUE)
    gg <- globalG.test(x, nb2listw(nb, style = "B", zero.policy = TRUE), zero.policy = TRUE)
    glob[[length(glob) + 1]] <- data.frame(weights = wn, window = vn, isolates = sum(card(nb) == 0),
      moran_I = unname(mi$estimate[1]), moran_z = unname(mi$statistic), moran_p = mi$p.value, moran_perm_p = mc$p.value,
      geary_C = unname(gc$estimate[1]), geary_z = unname(gc$statistic), geary_p = gc$p.value,
      generalG_z = unname(gg$statistic), generalG_p = gg$p.value)
    gz <- as.numeric(localG(x, lwb, zero.policy = TRUE))
    gp <- localG_perm(x, lwb, nsim = 999, zero.policy = TRUE)
    pperm <- attr(gp, "internals")[, "Pr(z != E(Gi)) Sim"]
    lm <- localmoran(x, lw, zero.policy = TRUE)
    tag <- paste0(gsub("[^A-Za-z0-9]", "", wn), "_", gsub("[^A-Za-z0-9]", "", vn))
    loc[[paste0("Gz_", tag)]] <- gz
    loc[[paste0("Gbin_", tag)]] <- sign(gz) * ifelse(abs(gz) >= qnorm(.995), 3, ifelse(abs(gz) >= qnorm(.975), 2, ifelse(abs(gz) >= qnorm(.95), 1, 0)))
    loc[[paste0("Gpperm_", tag)]] <- pperm
    loc[[paste0("Ii_", tag)]] <- lm[, "Ii"]; loc[[paste0("Iip_", tag)]] <- lm[, 5]
  }
}
G <- do.call(rbind, glob)
write.csv(G, "R_global_autocorrelation_1122.csv", row.names = FALSE)
write.csv(loc, "R_local_statistics_1122.csv", row.names = FALSE)
print(G, digits = 3)
cat("spdep", as.character(packageVersion("spdep")), "| R", R.version$major, R.version$minor, "\n")

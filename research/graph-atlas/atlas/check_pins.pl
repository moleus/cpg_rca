use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use LegacyArchive qw(archive_index);
use AtlasTables qw(rows);
use ApacheFields qw(load_json);

my ($manifest,$peer,$book) = @ARGV;
die "expected pin file, catalogue and casebook\n" unless @ARGV == 3;
my $a = archive_index();
my (%prefix,%repo,%rev,%known);
sub remember {
    my ($k,$p,@ids) = @_;
    $k =~ s/-\d+$//;
    $prefix{uc $k} = $repo{lc $p} = 1;
    $rev{$_} = 1 for @ids;
}
for my $k (keys %{$a->{issue}}) {
    remember($k,split m{/},$a->{issue}{$k});
}
my @past = qw(reserve next fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth);
for my $w (@past) {
    my $pin = load_json("$w.json");
    remember($_,@{$pin->{$_}}) for keys %$pin;
}
for my $w (qw(kafka flink zookeeper external),@past) {
    my $name = $w =~ /^(kafka|flink|zookeeper)$/ ? $w : "$w-pairs";
    for my $r (rows("results/$name.csv")) {
        remember($r->{issue},$r->{repo}//$w,@$r{qw(parent fix)});
        die $r->{issue} if $known{$r->{issue}}++;
    }
}
die 'history' unless keys %known == 4846;
my %catalogue;
for my $r (rows($peer)) {
    remember(@$r{qw(issue repo parent fix)});
    die $r->{issue} if exists $catalogue{$r->{issue}};
    $catalogue{$r->{issue}} = $r->{repo};
}
die 'catalogue' unless keys %catalogue == 9066;
my %casebook;
for my $r (rows($book)) {
    my $k = $r->{issue};
    die $k unless $catalogue{$k} eq $r->{repo} && !$casebook{$k}++;
}
die 'casebook' unless keys %casebook == 3356;
my $current = load_json($manifest);
die 'empty selection' unless keys %$current;
for my $k (sort keys %$current) {
    my ($p,$sha) = @{$current->{$k}};
    die $k unless $k =~ /^[A-Z][A-Z0-9]+$/ && $p =~ /^[A-Za-z0-9][A-Za-z0-9._-]*$/ && $sha =~ /^[a-f0-9]{40}$/;
    die "seen prefix, repository or revision $k $p\n" if $prefix{$k} || $repo{lc $p} || $rev{$sha};
    remember($k,$p,$sha);
    print "$k $p $sha\n";
}

use strict;
use warnings;
use Digest::SHA;
use Time::HiRes qw(sleep);

my ($root, $pause, $group) = @ARGV;
die "expected mirror root\n" unless defined $root;
die "unknown intake" if defined $group && $group !~ /\A(?:original|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth)\z/;
$pause //= 0;
$ENV{GIT_NO_LAZY_FETCH} = 1;
$ENV{GIT_NO_REPLACE_OBJECTS} = 1;
my (%cases, %pins, %selected, %budget, @order);
sub read_table {
    my ($path, $sep, $fn) = @_;
    open my $in, '<', $path or die "$path $!";
    while (<$in>) {
        chomp;
        next if /^issue,/;
        $fn->(split $sep, $_, -1);
    }
    close $in or die $!;
}
read_table($group ? "results/$group-pairs.csv" : 'results/through-eight.csv', qr/,/, sub {
    my ($k, $p, $wave) = @_;
    if ($group) {
        $wave = $group;
        $selected{$k} = {};
        $budget{$k} = 0;
    }
    die $k if exists $cases{$k} or $p !~ /^[a-z0-9.-]+$/;
    push @order, $k;
    $cases{$k} = [$p, $wave];
});
for my $wave ($group ? ($group) : qw(reserve next fourth fifth sixth seventh eighth)) {
    read_table("results/$wave-pairs.csv", qr/,/, sub {
        my ($k, $p, $parent, $fix) = @_[0, 1, 6, 7];
        return unless exists $cases{$k};
        die $k if exists $pins{$k} or $p ne $cases{$k}[0] or $wave ne $cases{$k}[1];
        die $k unless $parent =~ /^[a-f0-9]{40}$/ and $fix =~ /^[a-f0-9]{40}$/;
        $pins{$k} = [$parent, $fix];
    });
}
for my $which ($group ? () : qw(past new)) {
    my $has_blob = $which eq 'new';
    read_table($has_blob ? 'eighth-files.tsv' : 'receiver-files.tsv', qr/\t/, sub {
        my ($k, $name, $blob) = @_;
        return unless exists $cases{$k};
        die "$k $name" if exists $selected{$k}{$name} or $has_blob != ($cases{$k}[1] eq 'eighth');
        die "$k $name" if $has_blob and $blob !~ /^[a-f0-9]{40}$/;
        $selected{$k}{$name} = $blob // '';
    });
    read_table("results/file-budget-$which.csv", qr/,/, sub {
        my ($k, $p, $n) = @_[0, 1, 6];
        die $k if exists $budget{$k} or !exists $cases{$k} or $cases{$k}[0] ne $p;
        $budget{$k} = $n;
    });
}
$| = 1;
print "issue,repo,dataset,parent,tree,entries,regular_java,nonregular_java,links,submodules,selected,verified_blobs,omitted,java_manifest_sha256\n";
for my $k (@order) {
    die $k unless exists $pins{$k} and exists $budget{$k} and keys %{$selected{$k}} == $budget{$k};
    my ($repo, $wave) = @{$cases{$k}};
    my ($parent, $fix) = @{$pins{$k}};
    my @git = ('git', '-C', "$root/$repo.git");
    open my $refs, '-|', @git, 'rev-parse', "$fix^", "$parent^{tree}" or die $!;
    chomp(my @values = <$refs>);
    close $refs or die $k;
    my ($direct, $tree) = @values;
    die $k unless @values == 2 and $direct eq $parent and $tree =~ /^[a-f0-9]{40}$/;
    open my $git, '-|', @git, 'ls-tree', '-rz', '--full-tree', $tree or die $!;
    my %files;
    my ($entries, $java, $other, $links, $modules, $found, $blobs) = (0) x 7;
    local $/ = "\0";
    while (<$git>) {
        chomp;
        ++$entries;
        ++$links if /^120000 /;
        ++$modules if /^160000 /;
        next unless /\.java\z/;
        if (!/^100(?:644|755) blob ([a-f0-9]{40})\t(.*)\z/s) { ++$other; next }
        my ($blob, $name) = ($1, $2);
        ++$java;
        $files{$name} = $blob;
        next unless exists $selected{$k}{$name};
        ++$found;
        my $expected = $selected{$k}{$name};
        next unless length $expected;
        die "wrong blob $k $name" unless $expected eq $blob;
        ++$blobs;
    }
    close $git or die $k;
    die "missing files in $k" unless $java and $found == $budget{$k} and keys %files == $java;
    my $hash = Digest::SHA->new(256);
    $hash->add("$files{$_}  $_\n") for sort keys %files;
    my @prior = $group ? ('','','') : ($found, $blobs, $java - $found);
    print join(',', $k, $repo, $wave, $parent, $tree, $entries, $java, $other, $links, $modules,
               @prior, $hash->hexdigest), "\n";
    sleep $pause if $pause;
}

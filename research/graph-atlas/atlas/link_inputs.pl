use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(load_json digest stamp log_lines production);
use Time::HiRes qw(sleep);

my ($root, $wave, $summary, @pick) = @ARGV;
die "expected root, wave and summary path\n" unless defined $summary;
my $pins = load_json("$wave.json");
my %used;
$ENV{GIT_NO_LAZY_FETCH} = 1;
$ENV{GIT_NO_REPLACE_OBJECTS} = 1;
open my $out, '>', $summary or die $!;
print $out "prefix,repo,issues,with_logs,unique_link_with_logs,chronological,production_change\n";
print "issue,repo,fields_sha256,links,strict,logs,parent,fix,files\n";
for my $prefix (@pick ? @pick : sort keys %$pins) {
    my ($repo, $head) = @{$pins->{$prefix}};
    my @git = ('git','-C',"$root/$wave/$repo.git",'-c','core.quotepath=false');
    my @aliases = grep { $pins->{$_}[0] eq $repo } keys %$pins;
    my $pattern = join '|', @aliases;
    my (%links, %seen);
    open my $history, '-|', @git, 'log','--no-use-mailmap','--no-merges','--format=%H %P %ct %s',$head or die $!;
    while (<$history>) {
        my ($fix,$parent,$t,$s) = split / /, $_, 4;
        next unless length($parent) == 40 and defined $s and $s !~ /\brevert(?:ed|s|ing)?\b/i;
        my %keys;
        while ($s =~ /(?<![A-Z0-9])($pattern)-(\d+)\b/ig) { $keys{uc($1)."-$2"} = 1 }
        next unless keys %keys == 1;
        push @{$links{(keys %keys)[0]}}, [$fix,$parent,$t];
    }
    close $history or die $repo;
    my ($total, $logged, $unique, $chrono, $pairs) = (0) x 5;
    my $expected;
    for my $file (sort glob "$root/$wave/jira/$prefix/*.json") {
        my $page = load_json($file);
        die $file unless $page->{startAt} == $total;
        die "$file total" unless defined $page->{total} && $page->{total} =~ /^\d+$/
            && (!defined $expected || $page->{total} == $expected);
        $expected = $page->{total};
        for my $issue (@{$page->{issues}}) {
            my ($k,$fields) = @$issue{qw(key fields)};
            die $k if $seen{$k}++ or $k !~ /^$prefix-\d+$/;
            ++$total;
            my $logs = log_lines($fields->{description});
            next unless $logs;
            ++$logged;
            next unless exists $links{$k} and @{$links{$k}} == 1;
            ++$unique;
            my ($fix,$parent,$time) = @{$links{$k}[0]};
            next if $time < stamp($fields->{created});
            ++$chrono;
            open my $diff, '-|', @git, 'diff-tree','--no-commit-id','--no-renames','--diff-filter=M','-r','-z','--name-only',$parent,$fix or die $!;
            my $files = 0;
            { local $/ = "\0"; while (<$diff>) { chomp; ++$files if production($_,$wave) } }
            close $diff or die $k;
            next unless $files;
            die $fix if $used{$fix}++;
            ++$pairs;
            print join(',', $k,$repo,digest($fields),1,1,$logs,$parent,$fix,$files), "\n";
        }
        sleep 0.18;
    }
    die "$prefix pagination" unless defined $expected && $total == $expected;
    print $out join(',', $prefix,$repo,$total,$logged,$unique,$chrono,$pairs), "\n";
}
close $out or die $!;

use strict;
use warnings FATAL => 'all';
use Test::More;
use Digest::SHA;
use File::Temp qw(tempfile);
use IPC::Open3;
use Symbol qw(gensym);
use List::Util qw(sum);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use LegacyArchive qw(archive_index overlap);
use ApacheFields qw(load_json);
chdir "$FindBin::Bin/.." or die $!;

open my $lock,'<','results/seventeenth-lock.sha256' or die $!;
my @locked = <$lock>;
close $lock or die $!;
is(scalar @locked,13,'scoring and intake lock');
for (@locked) {
    my ($sha,$path) = /^(\w{64})  (\S+)$/ or die $_;
    open my $h,'<:raw',$path or die $!;
    is(Digest::SHA->new(256)->addfile($h)->hexdigest,$sha,$path);
    close $h or die $!;
}
my $pins = load_json('seventeenth.json');
my $archive = archive_index();
my $cohort = index_by('results/seventeenth-cohort.csv','prefix');
my $links = index_by('results/seventeenth-link.csv','prefix');
is(scalar keys %$pins,11,'project selection');
is_deeply([sort keys %$pins],[sort keys %$cohort],'all pages');
is_deeply([sort keys %$pins],[sort keys %$links],'all outcomes');
is(sum(map {$_->{pages}} values %$cohort),14,'pages');
my @counts = map { my $field=$_; sum(map {$_->{$field}} values %$links) }
    qw(issues with_logs unique_link_with_logs chronological production_change);
is_deeply(\@counts,[3325,222,115,115,81],'intake funnel');
my @tables = map { index_by("results/seventeenth-$_.csv",'issue') } qw(census overlap observations opaque);
my (%tree,%base,%fix,%used,@foreign,@same);
my ($paths,$blobs,$lines,$single,$uuid,$timed) = (0) x 6;
for my $r (rows('results/seventeenth-pairs.csv')) {
    my ($k,$p,$a,$b) = @$r{qw(issue repo parent fix)};
    my ($prefix) = $k =~ /^([A-Z0-9]+)-\d+$/ or die $k;
    ++$used{$prefix};
    my ($c,$o,$e,$u) = map { delete $_->{$k} or die $k } @tables;
    die $k unless $p eq $pins->{$prefix}[0] && $a eq $c->{parent} && !$base{$a}++
        && !$fix{$b}++ && !$tree{$c->{tree}}++ && $c->{regular_java} > 0
        && $c->{java_manifest_sha256} =~ /^[a-f0-9]{64}$/ && $r->{logs} == $e->{lines};
    die $k if grep { $_ } overlap($archive,$k,$p,$a,$b);
    die $k if grep { $_->{repo} ne $p } ($c,$o,$e,$u);
    die $k if grep { $_ } @$c{qw(nonregular_java links submodules)};
    die $k if grep {length} @$o{qw(raw source within_raw within_source)};
    $paths += $c->{regular_java};
    $blobs += $o->{blobs};
    $lines += $e->{lines};
    ++$single if $e->{lines} == 1;
    ++$uuid if $u->{repeated_ids};
    $timed += $e->{timed_ids} + $u->{timed_ids};
    push @foreign,$k if length $o->{words};
    push @same,$k if length $o->{within_words};
}
is_deeply([map {scalar keys %$_} @tables],[0,0,0,0],'identity joins');
for my $p (sort keys %$pins) {
    my $l = $links->{$p};
    is_deeply([@$l{qw(repo issues production_change)}],[$pins->{$p}[0],$cohort->{$p}{issues},$used{$p}//0],$p);
}
is_deeply([scalar(keys %used),scalar(keys %tree),$paths,$blobs],[4,81,74413,190],'complete manifests');
is_deeply([sort @foreign],['CARBONDATA-1781'],'cross-project symptoms');
is_deeply([sort @same],[qw(CARBONDATA-1946 CARBONDATA-1991 CARBONDATA-3460 EAGLE-641 EAGLE-755)],'within-project symptoms');
is_deeply([$lines,$single,$uuid,$timed],[430,36,3,0],'observations');
my $future='results/prospective-projects.json';
my $proposed=load_json($future);
is(scalar keys %$proposed,17,'candidate repositories before reading reports');
if (my $dir = $ENV{ARCHIVE_INPUTS}) {
    my @cmd = ($^X,'atlas/check_pins.pl');
    my @ref = ("$dir/peer-hard-audit.csv","$dir/casebook-peer.txt");
    open my $p,'-|',@cmd,'seventeenth.json',@ref or die $!;
    my @output = <$p>;
    close $p or die $?;
    is_deeply(\@output,[map {"$_ @{$pins->{$_}}\n"} sort keys %$pins],'full pin screen');
    @cmd=($^X,'atlas/prospective_pins.pl');
    open my $next,'-|',@cmd,$future,@ref or die $!;
    my @screen=<$next>;
    close $next or die $?;
    is_deeply(\@screen,[map {"$_ @{$proposed->{$_}}\n"} sort keys %$proposed],'extended pin screen');
    my ($example)=rows('results/seventeenth-pairs.csv');
    my $unused='a' x 40;
    for my $case ((map {['UNSEEN',$_,$unused]} qw(poi-xmlbeans phoenix hive eagle)),
            ['EAGLE','unseen',$unused], map {['UNSEEN','unseen',$_]} ($pins->{EAGLE}[1],@$example{qw(parent fix)})) {
        my ($key,$bad,$rev)=@$case;
        my ($h,$tmp) = tempfile(UNLINK=>1);
        print {$h} '{"'.$key.'":["'.$bad.'","'.$rev.'"]}';
        close $h or die $!;
        my $err = gensym();
        my $pid = open3(undef,my $out,$err,@cmd,$tmp,@ref);
        my $message = join '',<$err>;
        waitpid($pid,0) == $pid or die $!;
        isnt($?,0,"reject $bad");
        like($message,qr/(?:seen prefix, repository or revision|seventeenth overlap) \Q$key $bad\E/,"identity of $bad");
    }
}
done_testing();

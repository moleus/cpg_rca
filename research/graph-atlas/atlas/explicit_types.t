use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use FormatBinding qw(format_types binding);
use ReportChannels qw(observations);
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use JSON::PP;
chdir "$FindBin::Bin/.." or die $!;
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;

is_deeply([format_types('did not match expected format EventBody.',"Cannot construct instance of 'demo.EventBody'")],['EventBody']);
is_deeply([format_types('Cannot instantiate an arbitrary type','logging EventBody failed')],[]);
my $fixture=<<'END';
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;
class EventBody {
    @JsonProperty(KEY) private final long time;
    @JsonCreator
    public EventBody(long time) { this.time = time; }
}
END
is_deeply([binding('EventBody',$fixture)],[5,6]);
is_deeply([binding('Other',$fixture)],[]);
for my $mutant ($fixture =~ s/\@JsonCreator//r,$fixture =~ s/\(long time/\(\@JsonProperty(KEY) long time/r,
    $fixture =~ s/this.time/this.other/r,$fixture =~ s/\@JsonProperty\(KEY\)//r,$fixture . "class Other {}",
    $fixture =~ s/\(long time\)/(long time, int x)/r) {
    is_deeply([binding('EventBody',$mutant)],[]);
}
my $q='FLINK-38098';
my $index=index_by('results/explicit-types.csv','issue');
is(scalar keys %$index,514);
is_deeply([grep {$index->{$_}{named_types}} keys %$index],[$q]);
is_deeply([@{$index->{$q}}{qw(distant log_stem named_constructor prior deep)}],[1,1,1,0,0]);
my $groups=index_by('results/explicit-groups.csv',qw(group subset));
for my $k (qw(distant later archive_disjoint)) {
    for my $field (qw(reports prior deep ceiling neither)) {
        is($groups->{"$k/all"}{$field},$groups->{"$k/visible"}{$field}+$groups->{"$k/unmentioned"}{$field});
    }
}
my $cases=index_by('results/remote-distance-cases.csv','issue');
is(scalar keys %$cases,271);
my @distant=grep {$_->{distant}} values %$cases;
is(scalar @distant,27);
ok(!grep {!$_->{strict} || $_->{frame_stem} || $_->{role} || ($_->{nearest}>=0 && $_->{nearest}<3)} @distant);
is(scalar(grep {$_->{neither}} @distant),7);
my $root=$ENV{EXPLICIT_INPUTS};
if (!$root) {
    done_testing;
    exit;
}
sub capture {
    open my $h,'-|',@_ or die $!;
    local $/;
    my $value=<$h>;
    close $h or die "@_ failed";
    return $value;
}
my $run=capture($^X,'atlas/explicit_types.pl',$root);
open my $fp,'<','results/explicit-types.csv' or die $!;
is(sha256_hex($run),sha256_hex(join('',<$fp>)),'source replay');
my $text=decode_json(capture('jq','-c','.issues[] | select(.key == "FLINK-38098") | .fields.description',glob "$root/jira-all-*.json"));
my $wrapped=index_by('results/wrapped.csv',qw(wave issue));
is(sha256_hex(encode_utf8($text)),$wrapped->{"original/$q"}{desc_sha256});
my ($l,$x)=observations($text);
my @type=format_types(@$l,grep {!/^\s*Suppressed:/} @$x);
is(scalar @type,1);
my $pairs=index_by('results/original-pairs.csv','issue');
my ($repo,$parent,$fix)=@{$pairs->{$q}}{qw(repo parent fix)};
my @git=('git','-C',"$root/$repo.git");
my @files=grep {m{(?:^|/)\Q$type[0]\E\.java$}} split /\0/,capture(@git,'ls-tree','-rz','--name-only',$parent);
is(scalar @files,1);
my @lines=binding($type[0],capture(@git,'show',"$parent:$files[0]"));
is(scalar @lines,2);
my $guess="$files[0]:$lines[0]-$lines[1] $type[0]";
my @labels=map {$_->{method}} grep {$_->{issue} eq $q} rows('whole/results/full-roots/targets.csv');
is_deeply(\@labels,[$guess]);
is_deeply([binding($type[0],capture(@git,'show',"$fix:$files[0]"))],[]);
done_testing;
